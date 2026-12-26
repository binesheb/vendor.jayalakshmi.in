"""SRM-020 synthetic device/session lifecycle tests."""
import time
from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from config import audit, mfa, session_security
from config.catalog.models import PortalSession, SessionControl, AuditLedger
from config.password_security import START,LAST
from config.test_mfa import force_mfa_login

PASSWORD="Synthetic-session-only!842"
NEW="Second-synthetic-session!943"
ADMIN="Synthetic-admin-only!291"


class ActiveSessionTests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.user=U.objects.create_user("session-user",password=PASSWORD)
        self.other=U.objects.create_user("other-user",password=PASSWORD)
        self.admin=U.objects.create_superuser("session-admin",password=ADMIN)
        self.url=reverse("my_sessions")

    def login(self,c,user=None,pw=PASSWORD):
        user=user or self.user
        r=c.post(reverse("login"),{"username":user.username,"password":pw},secure=True,
                 HTTP_USER_AGENT="Mozilla Android Chrome/123 PRIVATE-MARKER",REMOTE_ADDR="198.51.100.23")
        self.assertEqual(r.status_code,302)
        return PortalSession.objects.get(pk=c.session[session_security.SESSION_ID])

    def admin_login(self,recent=True):
        c=Client()
        force_mfa_login(c,self.admin)
        if recent:
            s=c.session
            s[mfa.RECENT_KEY]=int(time.time())
            s.save()
        return c

    def test_login_metadata_and_individual_revocation(self):
        a,b=Client(),Client()
        first=self.login(a)
        second=self.login(b)
        self.assertEqual(first.browser,"Chrome")
        self.assertEqual(first.device,"Android")
        raw=b.session.session_key
        r=a.get(self.url,secure=True)
        self.assertContains(r,"Current session")
        self.assertNotContains(r,raw)
        self.assertNotContains(r,second.key_digest)
        self.assertNotContains(r,"PRIVATE-MARKER")
        self.assertNotContains(r,"198.51.100.23")
        self.assertEqual(a.post(self.url,{"operation":"one","session":second.pk},secure=True).status_code,302)
        # Server-side record is decisive even if Django cookie/session row still exists.
        self.assertTrue(Session.objects.filter(session_key=raw).exists())
        self.assertRedirects(b.get(reverse("change_password"),secure=True),reverse("login"),fetch_redirect_response=False)
        self.assertEqual(a.get(self.url,secure=True).status_code,200)
        second.refresh_from_db()
        self.assertIsNotNone(second.revoked)
        self.assertTrue(audit.verify()[0])

    def test_bulk_revocation_preserves_current_and_denies_unseen_legacy(self):
        a,b,legacy=Client(),Client(),Client()
        first=self.login(a)
        second=self.login(b)
        legacy.force_login(self.user)
        self.assertEqual(a.post(self.url,{"operation":"all"},secure=True).status_code,302)
        self.assertEqual(a.get(self.url,secure=True).status_code,200)
        self.assertEqual(b.get(self.url,secure=True).status_code,302)
        self.assertEqual(legacy.get(self.url,secure=True).status_code,302)
        self.assertTrue(SessionControl.objects.get(user=self.user).reject_legacy)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertIsNone(first.revoked)
        self.assertIsNotNone(second.revoked)
        new=self.login(Client())
        self.assertIsNone(new.revoked)

    def test_legacy_adoption_and_missing_record_fails_closed(self):
        c=Client()
        c.force_login(self.user)
        self.assertEqual(c.get(self.url,secure=True).status_code,200)
        row=PortalSession.objects.get(user=self.user)
        self.assertEqual(AuditLedger.objects.filter(payload__event="session_legacy_adopted").count(),1)
        self.assertEqual(c.get(self.url,secure=True).status_code,200)
        self.assertEqual(PortalSession.objects.filter(user=self.user).count(),1)
        row.delete()
        self.assertRedirects(c.get(self.url,secure=True),reverse("login"),fetch_redirect_response=False)

    def test_cross_user_and_admin_permissions(self):
        row=self.login(self.client)
        c=Client()
        self.login(c,self.other)
        self.assertEqual(c.post(self.url,{"operation":"one","session":row.pk},secure=True).status_code,404)
        url=reverse("admin_sessions",args=[self.user.pk])
        self.assertEqual(c.get(url,secure=True).status_code,403)
        admin=self.admin_login(recent=False)
        self.assertContains(admin.get(url,secure=True),"session-user")
        payload={"operation":"all","admin_password":ADMIN,"identity_confirmed":"yes"}
        self.assertEqual(admin.post(url,payload,secure=True).status_code,403)
        admin=self.admin_login()
        self.assertEqual(admin.post(url,payload,secure=True).status_code,302)
        self.assertEqual(self.client.get(self.url,secure=True).status_code,302)
        self.assertEqual(c.get(self.url,secure=True).status_code,200)
        self.assertEqual(admin.get(reverse("admin_sessions",args=[self.admin.pk]),secure=True).status_code,404)

    def test_self_revoke_logout_and_csrf(self):
        row=self.login(self.client)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.user)
        self.assertEqual(c.get(self.url,secure=True).status_code,200)
        self.assertEqual(c.post(self.url,{"operation":"all"},secure=True).status_code,403)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.assertEqual(self.client.post(self.url,{"operation":"one","session":row.pk},secure=True).status_code,302)
        self.assertNotIn("_auth_user_id",self.client.session)
        another=self.login(self.client)
        self.assertEqual(self.client.post(reverse("logout"),secure=True).status_code,302)
        another.refresh_from_db()
        self.assertEqual(another.ended_reason,"logout")

    def test_password_change_preserves_rotated_current_and_revokes_others(self):
        a,b=Client(),Client()
        current=self.login(a)
        old=self.login(b)
        key=a.session.session_key
        self.assertEqual(a.post(reverse("change_password"),{"old_password":PASSWORD,"new_password1":NEW,"new_password2":NEW},secure=True).status_code,302)
        self.assertNotEqual(a.session.session_key,key)
        self.assertEqual(a.session[session_security.SESSION_ID],str(current.pk))
        self.assertEqual(a.get(self.url,secure=True).status_code,200)
        old.refresh_from_db()
        self.assertEqual(old.ended_reason,"password_changed")
        self.assertEqual(b.get(self.url,secure=True).status_code,403)
        self.assertEqual(session_security.active_sessions(get_user_model().objects.get(pk=self.user.pk)).count(),1)

    @override_settings(PORTAL_SESSION_IDLE_SECONDS=60,SESSION_COOKIE_AGE=300)
    def test_timeout_observed_and_listing_filters_stale(self):
        row=self.login(self.client)
        s=self.client.session
        s[START]=int(time.time())-100
        s[LAST]=int(time.time())-61
        s.save()
        self.assertRedirects(self.client.get(self.url,secure=True),reverse("login"),fetch_redirect_response=False)
        row.refresh_from_db()
        self.assertEqual(row.ended_reason,"expired")
        other=self.login(Client())
        PortalSession.objects.filter(pk=other.pk).update(last_seen=timezone.now()-timedelta(seconds=61))
        self.assertFalse(session_security.active_sessions(self.user).exists())

    def test_mfa_pending_not_registered_and_completion_registers(self):
        import pyotp
        from config.catalog.models import MFAState, MFATicket
        state=MFAState.objects.create(user=self.user,totp_secret=mfa.encrypt_secret(pyotp.random_base32()))
        r=self.client.post(reverse("login"),{"username":self.user.username,"password":PASSWORD},secure=True)
        self.assertRedirects(r,reverse("mfa_challenge"),fetch_redirect_response=False)
        self.assertFalse(PortalSession.objects.filter(user=self.user).exists())
        r=self.client.post(reverse("mfa_challenge"),{"action":"totp","code":pyotp.TOTP(mfa.decrypt_secret(state.totp_secret)).now()},secure=True)
        self.assertEqual(r.status_code,302)
        row=PortalSession.objects.get(user=self.user)
        self.assertEqual(row.mfa_version,state.version)
        self.assertEqual(self.client.get(self.url,secure=True).status_code,200)

    def test_mfa_enrollment_rotates_key_preserves_current_identity(self):
        import pyotp
        from config.catalog.models import MFATicket
        row=self.login(self.client)
        stale=Client()
        self.login(stale)
        old_key=self.client.session.session_key
        self.assertEqual(self.client.post(reverse("mfa_manage"),{"action":"add","password":PASSWORD},secure=True).status_code,302)
        self.assertEqual(self.client.post(reverse("mfa_challenge"),{"action":"totp_setup"},secure=True).status_code,200)
        ticket=MFATicket.objects.get(pk=self.client.session[mfa.TICKET_KEY])
        secret=mfa.decrypt_secret(ticket.pending_totp)
        self.assertEqual(self.client.post(reverse("mfa_challenge"),{"action":"totp_enroll","code":pyotp.TOTP(secret).now()},secure=True).status_code,200)
        self.assertNotEqual(self.client.session.session_key,old_key)
        self.assertEqual(self.client.session[session_security.SESSION_ID],str(row.pk))
        self.assertEqual(self.client.get(self.url,secure=True).status_code,200)
        self.assertEqual(stale.get(self.url,secure=True).status_code,302)

    def test_revocation_audit_failure_rolls_back(self):
        row=self.login(self.client)
        with patch("config.session_security.audit.append",side_effect=RuntimeError("ledger unavailable")):
            with self.assertRaises(RuntimeError):
                session_security.revoke_one(self.user,self.user,row.pk)
        row.refresh_from_db()
        self.assertIsNone(row.revoked)
        self.assertEqual(self.client.get(self.url,secure=True).status_code,200)


from django.test import TransactionTestCase
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.db import connections


class ConcurrentRevocationTests(TransactionTestCase):
    def test_legacy_adoption_racing_bulk_revoke_cannot_survive(self):
        user=get_user_model().objects.create_user("parallel-session")
        client=Client()
        client.force_login(user)
        barrier=Barrier(2)
        url=reverse("my_sessions")
        def adopt():
            try:
                barrier.wait(timeout=15)
                return client.get(url,secure=True).status_code
            finally:
                connections.close_all()
        def revoke():
            try:
                actor=get_user_model().objects.get(pk=user.pk)
                barrier.wait(timeout=15)
                return session_security.revoke_all(actor,actor)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(adopt)
            b=pool.submit(revoke)
            self.assertIn(a.result(timeout=30),(200,302))
            b.result(timeout=30)
        self.assertIn(client.get(url,secure=True).status_code,(302,403))
        self.assertFalse(PortalSession.objects.filter(user=user,revoked__isnull=True).exists())
        self.assertTrue(audit.verify()[0])
