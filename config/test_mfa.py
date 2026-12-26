"""MFA verification with synthetic accounts and software-generated WebAuthn credentials."""
import base64
import hashlib
import json
import os
from unittest.mock import patch

import cbor2
import pyotp
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse

from config import mfa
from config.catalog.models import MFAState, MFAPasskey, MFARecoveryCode, MFATicket, AuditEvent

PASSWORD = "Synthetic-MFA-test-648!"
ORIGIN = "https://testserver"
RP = "testserver"

def force_mfa_login(client, user):
    """Other suites test authorization after authentication; establish synthetic MFA session explicitly."""
    client.force_login(user)
    if mfa.role_required(user):
        state = mfa.get_state(user)
        state.totp_secret = mfa.encrypt_secret(pyotp.random_base32())
        state.save(update_fields=["totp_secret"])
        session = client.session
        session[mfa.VERIFIED_KEY] = state.version
        session.save()

def b64(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")

def client_data(kind, challenge, origin=ORIGIN):
    return json.dumps({"type":kind,"challenge":challenge,"origin":origin}).encode()

class MFATests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("mfa-user", password=PASSWORD)
        self.user.groups.add(Group.objects.get(name="Purchase"))
        self.env = patch.dict(os.environ, {"MFA_RP_ID":RP,"MFA_ORIGIN":ORIGIN})
        self.env.start()
        self.addCleanup(self.env.stop)

    def login(self, client=None, user=None):
        client = client or self.client
        user = user or self.user
        return client.post(reverse("login"), {"username":user.username,"password":PASSWORD}, secure=True)

    def enroll_totp(self, client=None):
        client = client or self.client
        self.assertRedirects(self.login(client), reverse("mfa_challenge"), fetch_redirect_response=False)
        self.assertEqual(client.post(reverse("mfa_challenge"), {"action":"totp_setup"}, secure=True).status_code,200)
        t = MFATicket.objects.get(pk=client.session[mfa.TICKET_KEY])
        secret = mfa.decrypt_secret(t.pending_totp)
        response = client.post(reverse("mfa_challenge"), {"action":"totp_enroll","code":pyotp.TOTP(secret).now()}, secure=True)
        self.assertEqual(response.status_code,200)
        self.assertIn("_auth_user_id",client.session)
        return secret, response.context["codes"]

    def test_required_blocks_password_only_and_existing_sessions(self):
        insecure = Client().post(reverse("login"), {"username":self.user.username,"password":PASSWORD})
        self.assertEqual(insecure.status_code,403)
        self.assertRedirects(self.login(), reverse("mfa_challenge"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id",self.client.session)
        self.assertNotEqual(self.client.get(reverse("review_queue"), secure=True).status_code,200)
        stale = Client()
        stale.force_login(self.user)
        self.assertRedirects(stale.get(reverse("reports"),secure=True), reverse("login"), fetch_redirect_response=False)

    def test_enroll_totp_recovery_and_replay(self):
        secret,codes = self.enroll_totp()
        state = MFAState.objects.get(user=self.user)
        self.assertNotIn(secret,state.totp_secret)
        self.assertEqual(len(codes),10)
        self.assertFalse(MFARecoveryCode.objects.filter(digest=codes[0]).exists())
        second = Client()
        self.login(second)
        # The enrollment code cannot be reused to complete another login.
        r=second.post(reverse("mfa_challenge"),{"action":"totp","code":pyotp.TOTP(secret).at(state.last_totp_step*30)},secure=True)
        self.assertEqual(r.status_code,200)
        self.assertNotIn("_auth_user_id",second.session)
        r=second.post(reverse("mfa_challenge"),{"action":"recovery","code":codes[0]},secure=True)
        self.assertRedirects(r,reverse("dashboard"),fetch_redirect_response=False)
        third=Client()
        self.login(third)
        third.post(reverse("mfa_challenge"),{"action":"recovery","code":codes[0]},secure=True)
        self.assertNotIn("_auth_user_id",third.session)
        self.assertEqual(MFARecoveryCode.objects.filter(state=state).count(),9)
        fourth=Client()
        self.login(fourth)
        next_code=pyotp.TOTP(secret).at((state.last_totp_step+1)*30)
        r=fourth.post(reverse("mfa_challenge"),{"action":"totp","code":next_code},secure=True)
        self.assertRedirects(r,reverse("dashboard"),fetch_redirect_response=False)


    def test_expired_ticket_and_password_reset(self):
        self.login()
        ticket=MFATicket.objects.get(pk=self.client.session[mfa.TICKET_KEY])
        from django.utils import timezone
        ticket.expires=timezone.now()
        ticket.save(update_fields=["expires"])
        self.assertEqual(self.client.post(reverse("mfa_challenge"),{"action":"totp_setup"},secure=True).status_code,403)
        self.login()
        self.user.set_password("Different-synthetic-password!5")
        self.user.save()
        self.assertEqual(self.client.get(reverse("mfa_challenge"),secure=True).status_code,403)

    def test_cannot_remove_last_required_factor(self):
        self.enroll_totp()
        r=self.client.post(reverse("mfa_manage"),{"action":"remove_totp","password":PASSWORD},secure=True)
        self.assertEqual(r.status_code,403)
        self.assertTrue(MFAState.objects.get(user=self.user).totp_secret)

    def test_csrf_and_throttle(self):
        c=Client(enforce_csrf_checks=True)
        c.get(reverse("login"),secure=True)
        token=c.cookies["csrftoken"].value
        c.post(reverse("login"),{"username":self.user.username,"password":PASSWORD,"csrfmiddlewaretoken":token},secure=True,HTTP_REFERER=ORIGIN+"/accounts/login/")
        self.assertEqual(c.post(reverse("mfa_challenge"),{"action":"totp_setup"},secure=True).status_code,403)
        self.login()
        for _ in range(5):
            self.client.post(reverse("mfa_challenge"),{"action":"totp","code":"000000"},secure=True)
        self.assertEqual(self.client.post(reverse("mfa_challenge"),{"action":"totp_setup"},secure=True).status_code,429)

    def test_webauthn_real_registration_and_assertion(self):
        self.login()
        opt=self.client.post(reverse("mfa_passkey_options",args=["register"]),{},secure=True).json()
        key=ec.generate_private_key(ec.SECP256R1())
        pub=key.public_key().public_numbers()
        cred=b"synthetic-credential-id"
        cose={1:2,3:-7,-1:1,-2:pub.x.to_bytes(32,"big"),-3:pub.y.to_bytes(32,"big")}
        auth=hashlib.sha256(RP.encode()).digest()+bytes([0x45])+b"\0"*4+b"\0"*16+len(cred).to_bytes(2,"big")+cred+cbor2.dumps(cose)
        registration={"id":b64(cred),"rawId":b64(cred),"type":"public-key","response":{
            "clientDataJSON":b64(client_data("webauthn.create",opt["challenge"])),
            "attestationObject":b64(cbor2.dumps({"fmt":"none","attStmt":{},"authData":auth}))}}
        r=self.client.post(reverse("mfa_passkey_verify",args=["register"]),json.dumps(registration),content_type="application/json",secure=True)
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(len(r.json()["codes"]),10)
        self.assertTrue(MFAPasskey.objects.filter(state__user=self.user).exists())
        second=Client()
        self.login(second)
        opt=second.post(reverse("mfa_passkey_options",args=["authenticate"]),{},secure=True).json()
        data=client_data("webauthn.get",opt["challenge"])
        auth=hashlib.sha256(RP.encode()).digest()+bytes([0x05])+(1).to_bytes(4,"big")
        sig=key.sign(auth+hashlib.sha256(data).digest(),ec.ECDSA(hashes.SHA256()))
        assertion={"id":b64(cred),"rawId":b64(cred),"type":"public-key","response":{
            "clientDataJSON":b64(data),"authenticatorData":b64(auth),"signature":b64(sig)}}
        r=second.post(reverse("mfa_passkey_verify",args=["authenticate"]),json.dumps(assertion),content_type="application/json",secure=True)
        self.assertEqual(r.status_code,200,r.content)
        self.assertIn("_auth_user_id",second.session)
        third=Client()
        self.login(third)
        challenge=third.post(reverse("mfa_passkey_options",args=["authenticate"]),{},secure=True).json()["challenge"]
        wrong=client_data("webauthn.get",challenge,"https://wrong.invalid")
        auth2=hashlib.sha256(RP.encode()).digest()+bytes([0x05])+(2).to_bytes(4,"big")
        wrong_assertion={"id":b64(cred),"rawId":b64(cred),"type":"public-key","response":{
            "clientDataJSON":b64(wrong),"authenticatorData":b64(auth2),
            "signature":b64(key.sign(auth2+hashlib.sha256(wrong).digest(),ec.ECDSA(hashes.SHA256())))}}
        r=third.post(reverse("mfa_passkey_verify",args=["authenticate"]),json.dumps(wrong_assertion),content_type="application/json",secure=True)
        self.assertEqual(r.status_code,400)
        third.post(reverse("mfa_passkey_options",args=["authenticate"]),{},secure=True)
        r=third.post(reverse("mfa_passkey_verify",args=["authenticate"]),json.dumps(assertion),content_type="application/json",secure=True)
        self.assertEqual(r.status_code,400)
        self.assertNotIn("_auth_user_id",third.session)
        self.assertEqual(MFAPasskey.objects.get(state__user=self.user).sign_count,1)

    def test_policy_and_assisted_reset(self):
        secret,codes=self.enroll_totp()
        admin=get_user_model().objects.create_superuser("mfa-admin",password=PASSWORD)
        a=Client()
        force_mfa_login(a,admin)
        session=a.session
        import time
        session[mfa.RECENT_KEY]=int(time.time())
        session.save()
        target_group=Group.objects.create(name="Portal: Showroom")
        self.assertEqual(self.client.post(reverse("mfa_policy"),{"action":"policy","group":target_group.pk,"required":"yes","password":PASSWORD},secure=True).status_code,403)
        self.assertEqual(a.post(reverse("mfa_policy"),{"action":"policy","group":target_group.pk,"required":"yes","password":PASSWORD},secure=True).status_code,302)
        scoped=get_user_model().objects.create_user("mfa-scoped",password=PASSWORD)
        scoped.groups.add(target_group)
        self.assertRedirects(self.login(Client(),scoped),reverse("mfa_challenge"),fetch_redirect_response=False)
        data={"action":"reset","user":self.user.pk,"password":PASSWORD}
        self.assertEqual(a.post(reverse("mfa_policy"),data,secure=True).status_code,403)
        data["identity_confirmed"]="yes"
        self.assertEqual(a.post(reverse("mfa_policy"),data,secure=True).status_code,302)
        state=MFAState.objects.get(user=self.user)
        self.assertTrue(state.force_enrollment)
        self.assertFalse(state.totp_secret or state.recovery_codes.exists())
        self.assertRedirects(self.client.get(reverse("reports"),secure=True),reverse("login"),fetch_redirect_response=False)
        self.assertTrue(AuditEvent.objects.filter(actor=admin,target=self.user,action="mfa_admin_reset").exists())

    def test_optional_enrollment_and_removal(self):
        self.user.groups.clear()
        self.assertRedirects(self.login(),reverse("dashboard"),fetch_redirect_response=False)
        self.assertEqual(self.client.post(reverse("mfa_manage"),{"action":"add","password":PASSWORD},secure=True).status_code,302)
        self.client.post(reverse("mfa_challenge"),{"action":"totp_setup"},secure=True)
        ticket=MFATicket.objects.get(pk=self.client.session[mfa.TICKET_KEY])
        secret=mfa.decrypt_secret(ticket.pending_totp)
        r=self.client.post(reverse("mfa_challenge"),{"action":"totp_enroll","code":pyotp.TOTP(secret).now()},secure=True)
        self.assertEqual(r.status_code,200)
        self.assertRedirects(self.login(Client()),reverse("mfa_challenge"),fetch_redirect_response=False)
        self.assertEqual(self.client.post(reverse("mfa_manage"),{"action":"remove_totp","password":PASSWORD},secure=True).status_code,302)
        self.assertFalse(MFAState.objects.get(user=self.user).recovery_codes.exists())
        self.assertRedirects(self.login(Client()),reverse("dashboard"),fetch_redirect_response=False)

    def test_passkey_wrong_origin_and_challenge_consumption(self):
        self.login()
        result=self.client.post(reverse("mfa_passkey_options",args=["register"]),{},secure=True,HTTP_HOST="localhost")
        self.assertEqual(result.status_code,400)
        opt=self.client.post(reverse("mfa_passkey_options",args=["register"]),{},secure=True).json()
        data={"id":"YQ","rawId":"YQ","type":"public-key","response":{"clientDataJSON":b64(client_data("webauthn.create",opt["challenge"],"https://wrong.invalid")),"attestationObject":"YQ"}}
        result=self.client.post(reverse("mfa_passkey_verify",args=["register"]),json.dumps(data),content_type="application/json",secure=True)
        self.assertEqual(result.status_code,400)
        result=self.client.post(reverse("mfa_passkey_verify",args=["register"]),json.dumps(data),content_type="application/json",secure=True)
        self.assertEqual(result.status_code,403)
        self.assertNotIn("_auth_user_id",self.client.session)

    def test_optional_last_factor_removal_revokes_other_sessions(self):
        self.user.groups.clear()
        old_password = Client()
        self.assertRedirects(self.login(old_password),reverse("dashboard"),fetch_redirect_response=False)
        self.assertRedirects(self.login(),reverse("dashboard"),fetch_redirect_response=False)
        self.client.post(reverse("mfa_manage"),{"action":"add","password":PASSWORD},secure=True)
        self.client.post(reverse("mfa_challenge"),{"action":"totp_setup"},secure=True)
        ticket=MFATicket.objects.get(pk=self.client.session[mfa.TICKET_KEY])
        secret=mfa.decrypt_secret(ticket.pending_totp)
        response=self.client.post(reverse("mfa_challenge"),{"action":"totp_enroll","code":pyotp.TOTP(secret).now()},secure=True)
        codes=response.context["codes"]
        old_verified=Client()
        self.login(old_verified)
        old_verified.post(reverse("mfa_challenge"),{"action":"recovery","code":codes[0]},secure=True)
        self.assertIn("_auth_user_id",old_verified.session)
        self.assertEqual(self.client.post(reverse("mfa_manage"),{"action":"remove_totp","password":PASSWORD},secure=True).status_code,302)
        for stale in (old_password,old_verified):
            self.assertRedirects(stale.get(reverse("mfa_manage"),secure=True),reverse("login"),fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("mfa_manage"),secure=True).status_code,200)
        fresh=Client()
        self.assertRedirects(self.login(fresh),reverse("dashboard"),fetch_redirect_response=False)
        self.assertEqual(fresh.get(reverse("mfa_manage"),secure=True).status_code,200)
