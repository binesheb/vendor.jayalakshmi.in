import time
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from config import mfa
from config.catalog.models import PasswordHistory, AuditEvent, MFAState
from config.password_security import START, LAST
from config.test_mfa import force_mfa_login

OLD = "Initial-synthetic-password!937"
NEW = "Second-distinct-credential!841"
THIRD = "Third-distinct-credential!729"

class PasswordSessionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("policy-user", password=OLD)
    def login(self, client, password=OLD, secure=True):
        return client.post(reverse("login"), {"username": self.user.username, "password": password}, secure=secure)
    def change(self, client, old, new):
        return client.post(reverse("change_password"), {"old_password":old,"new_password1":new,"new_password2":new}, secure=True)
    def test_password_history_and_other_sessions_revoked(self):
        other=Client()
        self.login(other)
        self.login(self.client)
        self.assertRedirects(self.change(self.client,OLD,NEW),reverse("dashboard"),fetch_redirect_response=False)
        self.assertEqual(PasswordHistory.objects.filter(user=self.user).count(),1)
        self.assertTrue(AuditEvent.objects.filter(actor=self.user,target=self.user,action="password_changed").exists())
        self.assertRedirects(other.get(reverse("change_password"),secure=True),reverse("login")+"?next="+reverse("change_password"),fetch_redirect_response=False)
        self.assertEqual(self.change(self.client,NEW,OLD).status_code,200)
        self.assertEqual(self.change(self.client,NEW,NEW).status_code,200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        self.assertNotEqual(PasswordHistory.objects.get(user=self.user).encoded,OLD)
    @override_settings(PORTAL_SESSION_IDLE_SECONDS=60, SESSION_COOKIE_AGE=300)
    def test_session_idle_and_absolute_expiry(self):
        for start,last in ((100,61),(301,1)):
            c=Client()
            self.login(c)
            s=c.session
            now=int(time.time())
            s[START]=now-start
            s[LAST]=now-last
            s.save()
            self.assertRedirects(c.get(reverse("change_password"),secure=True),reverse("login"),fetch_redirect_response=False)
            self.assertNotIn("_auth_user_id",c.session)
        c=Client()
        self.login(c)
        s=c.session
        s[START]=int(time.time())-40
        s[LAST]=int(time.time())-20
        s.save()
        start=s[START]
        self.assertEqual(c.get(reverse("change_password"),secure=True).status_code,200)
        self.assertEqual(c.session[START],start)
        self.assertGreater(c.session[LAST],s[LAST])
    def test_plaintext_credential_submission_denied(self):
        self.assertEqual(self.login(self.client,secure=False).status_code,403)
        self.login(self.client)
        self.assertEqual(self.client.post(reverse("change_password"),{"old_password":OLD,"new_password1":NEW,"new_password2":NEW}).status_code,403)
    def test_admin_reset_reauth_history_and_mfa_preserved(self):
        admin=get_user_model().objects.create_superuser("reset-admin",password=THIRD)
        c=Client()
        force_mfa_login(c,admin)
        s=c.session
        s[mfa.RECENT_KEY]=int(time.time())
        s.save()
        self.login(self.client)
        state=MFAState.objects.create(user=self.user,totp_secret=mfa.encrypt_secret("JBSWY3DPEHPK3PXP"))
        route=reverse("reset_account",args=[self.user.pk])
        self.assertEqual(c.post(route,{"password":NEW},secure=True).status_code,403)
        params={"password":NEW,"admin_password":THIRD,"identity_confirmed":"yes"}
        self.assertEqual(c.post(route,params,secure=True).status_code,302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        state.refresh_from_db()
        self.assertEqual(mfa.decrypt_secret(state.totp_secret),"JBSWY3DPEHPK3PXP")
        self.assertRedirects(self.login(Client(),NEW),reverse("mfa_challenge"),fetch_redirect_response=False)
        self.assertTrue(self.user.groups.filter(name="Password change required").exists())
        self.client.get(reverse("change_password"),secure=True)
        self.assertNotIn("_auth_user_id",self.client.session)
        params["password"]=OLD
        self.assertEqual(c.post(route,params,secure=True).status_code,200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        # The inline route uses the same confirmation and history checks.
        params.update(operation="reset",user_id=self.user.pk)
        self.assertEqual(c.post(reverse("manage_accounts"),params,secure=True).status_code,400)
    def test_disabled_password_cannot_be_reused_by_reset(self):
        admin=get_user_model().objects.create_superuser("disable-admin",password=THIRD)
        c=Client()
        force_mfa_login(c,admin)
        s=c.session
        s[mfa.RECENT_KEY]=int(time.time())
        s.save()
        c.post(reverse("toggle_account",args=[self.user.pk]),secure=True)
        self.user.refresh_from_db()
        self.assertFalse(self.user.has_usable_password())
        self.assertEqual(PasswordHistory.objects.filter(user=self.user).count(),1)
        self.assertEqual(c.post(reverse("reset_account",args=[self.user.pk]),{"password":OLD,"admin_password":THIRD,"identity_confirmed":"yes"},secure=True).status_code,200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.has_usable_password())
