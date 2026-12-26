from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connections
from django.test import Client, RequestFactory, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from config import login_abuse
from config.catalog.models import LoginSecurityEvent, LoginThrottle
from config.test_mfa import force_mfa_login


@override_settings(PORTAL_LOGIN_ACCOUNT_LIMIT=3, PORTAL_LOGIN_IP_LIMIT=4,
                   PORTAL_LOGIN_WINDOW_SECONDS=60, PORTAL_LOGIN_TRUSTED_PROXIES=frozenset())
class LoginAbuseTests(TestCase):
    def attempt(self, name, ip="192.0.2.1", password="wrong", **headers):
        return Client().post(reverse("login"), {"username": name, "password": password},
                             secure=True, REMOTE_ADDR=ip, **headers)

    def test_account_limit_cross_ip_normalization_and_expiry(self):
        for name, ip in (("Sample", "192.0.2.1"), ("SAMPLE", "192.0.2.2"), ("Ｓａｍｐｌｅ", "192.0.2.3")):
            self.assertEqual(self.attempt(name,ip).status_code,200)
        denied=self.attempt("sample","192.0.2.4")
        self.assertEqual(denied.status_code,429)
        self.assertTrue(1 <= int(denied["Retry-After"]) <= 60)
        self.assertEqual(self.attempt("sample","192.0.2.5").status_code,429)
        self.assertEqual(LoginSecurityEvent.objects.filter(kind="account_throttled").count(),1)
        LoginThrottle.objects.filter(pk=login_abuse.account_key("sample")).update(expires=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.attempt("sample","192.0.2.6").status_code,200)
        self.assertEqual(LoginThrottle.objects.get(pk=login_abuse.account_key("sample")).count,1)

    def test_ip_limit_across_accounts_spoofed_headers_ignored(self):
        for i in range(4):
            self.assertEqual(self.attempt(f"missing-{i}", HTTP_X_REAL_IP=f"203.0.113.{i+1}", HTTP_X_FORWARDED_FOR=f"198.51.100.{i+1}").status_code,200)
        for i in range(5):
            self.assertEqual(self.attempt(f"blocked-{i}",HTTP_X_REAL_IP=f"203.0.113.{i+10}").status_code,429)
        self.assertEqual(LoginSecurityEvent.objects.filter(kind="ip_throttled").count(),1)
        self.assertFalse(LoginThrottle.objects.filter(pk=login_abuse.account_key("blocked-0")).exists())
        self.assertEqual(self.attempt("different","192.0.2.2").status_code,200)

    @override_settings(PORTAL_LOGIN_TRUSTED_PROXIES=frozenset({"192.0.2.99"}))
    def test_trusted_proxy_single_ip_and_fallback(self):
        rf=RequestFactory()
        r=rf.post("/",REMOTE_ADDR="192.0.2.99",HTTP_X_REAL_IP="203.0.113.12",
                  HTTP_X_FORWARDED_FOR="192.0.2.5")
        self.assertEqual(login_abuse.client_bucket(r),"203.0.113.12")
        r.META["HTTP_X_REAL_IP"]="203.0.113.12, 198.51.100.5"
        self.assertEqual(login_abuse.client_bucket(r),"192.0.2.99")
        r.META["REMOTE_ADDR"]="198.51.100.10"
        r.META["HTTP_X_REAL_IP"]="203.0.113.12"
        self.assertEqual(login_abuse.client_bucket(r),"198.51.100.10")
        r.META["REMOTE_ADDR"]="::ffff:198.51.100.10"
        self.assertEqual(login_abuse.client_bucket(r),"198.51.100.10")
        r.META["REMOTE_ADDR"]="2001:db8:1234:5678::abcd"
        self.assertEqual(login_abuse.client_bucket(r),"2001:db8:1234:5678::/64")

    def test_audit_is_pseudonymous_and_scoped(self):
        password="Synthetic-allowed-test!987"
        user=get_user_model().objects.create_user("security-customer",password=password)
        self.assertEqual(self.attempt(user.username,password="secret-wrong").status_code,200)
        self.assertEqual(self.attempt(user.username,password=password).status_code,302)
        self.assertEqual(list(LoginSecurityEvent.objects.order_by("pk").values_list("kind",flat=True)),
                         ["password_rejected","password_verified"])
        for event in LoginSecurityEvent.objects.all():
            self.assertEqual(len(event.account_key),64)
            self.assertEqual(len(event.client_key),64)
            self.assertNotIn(user.username,event.account_key)
            self.assertNotIn("192.0.2.1",event.client_key)
        c=Client()
        c.force_login(user)
        self.assertEqual(c.get(reverse("admin_activity"),secure=True).status_code,403)
        admin=get_user_model().objects.create_superuser("security-auditor")
        force_mfa_login(c,admin)
        response=c.get(reverse("admin_activity"),secure=True)
        self.assertContains(response,"Password Rejected")
        self.assertNotContains(response,"secret-wrong")
        self.assertNotContains(response,password)

    def test_account_blocked_attempts_charge_ip_budget(self):
        for _ in range(3):
            self.assertEqual(self.attempt("shared").status_code,200)
        self.assertEqual(self.attempt("shared").status_code,429)
        self.assertEqual(self.attempt("unrelated").status_code,429)


@override_settings(PORTAL_LOGIN_ACCOUNT_LIMIT=3, PORTAL_LOGIN_IP_LIMIT=4,
                   PORTAL_LOGIN_WINDOW_SECONDS=60, PORTAL_LOGIN_TRUSTED_PROXIES=frozenset())
class LoginAbuseConcurrencyTests(TransactionTestCase):
    def test_parallel_admission_never_exceeds_limits(self):
        barrier=Barrier(8)
        def worker(i):
            close_old_connections()
            try:
                request=RequestFactory().post("/",{"username":"same"},REMOTE_ADDR="192.0.2.1")
                barrier.wait(timeout=10)
                return login_abuse.reserve(request).allowed
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(worker,range(8)))
        self.assertEqual(sum(results),3)
        self.assertEqual(LoginThrottle.objects.get(pk=login_abuse.account_key("same")).count,3)
        self.assertEqual(LoginSecurityEvent.objects.filter(kind="account_throttled").count(),1)
        self.assertEqual(LoginSecurityEvent.objects.filter(kind="ip_throttled").count(),1)

    def test_parallel_distinct_accounts_share_address_limit(self):
        barrier=Barrier(8)
        def worker(i):
            close_old_connections()
            try:
                request=RequestFactory().post("/",{"username":f"user-{i}"},REMOTE_ADDR="192.0.2.1")
                barrier.wait(timeout=10)
                return login_abuse.reserve(request).allowed
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(worker,range(8)))
        self.assertEqual(sum(results),4)
        self.assertEqual(LoginThrottle.objects.count(),5)
        self.assertEqual(LoginSecurityEvent.objects.filter(kind="ip_throttled").count(),1)
