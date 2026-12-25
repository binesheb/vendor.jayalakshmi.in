"""Security regression checks using Django's disposable test database."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, Client
from django.urls import reverse

class SecurityAcceptanceTests(TestCase):
    def test_cookie_policy(self):
        self.assertTrue(settings.SESSION_COOKIE_SECURE)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertTrue(settings.CSRF_COOKIE_SECURE)
        self.assertIn(settings.SESSION_COOKIE_SAMESITE, ("Lax", "Strict"))

    def test_security_headers(self):
        response = self.client.get(reverse("login"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertTrue(response.cookies[settings.CSRF_COOKIE_NAME]["secure"])

    def test_cross_origin_login_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.get(reverse("login"), secure=True)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        response = client.post(reverse("login"), {
            "username": "invalid", "password": "invalid",
            "csrfmiddlewaretoken": token,
        }, secure=True, HTTP_ORIGIN="https://untrusted.invalid")
        self.assertEqual(response.status_code, 403)

    def test_anonymous_password_change_denied(self):
        self.assertEqual(self.client.get(reverse("change_password"), secure=True).status_code, 302)

    def test_restricted_account_cannot_access_dashboard(self):
        user = get_user_model().objects.create_user(
            username="restricted-test", password="Test-only-password!937")
        user.groups.add(Group.objects.create(name="Password change required"))
        self.client.force_login(user)
        self.assertRedirects(self.client.get(reverse("dashboard"), secure=True),
                             reverse("change_password"), fetch_redirect_response=False)

    def test_session_cookie_after_login(self):
        user = get_user_model().objects.create_user(
            username="session-test", password="Test-only-password!937")
        response = self.client.post(reverse("login"), {
            "username": user.username, "password": "Test-only-password!937",
        }, secure=True)
        self.assertEqual(response.status_code, 302)
        cookie = response.cookies[settings.SESSION_COOKIE_NAME]
        self.assertTrue(cookie["secure"])
        self.assertTrue(cookie["httponly"])
