from config.test_mfa import force_mfa_login
"""Run only against Django's disposable test database."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, Client
from django.urls import reverse

class AccountAcceptanceTests(TestCase):
    def setUp(self):
        self.password = "Test-only-credential!837"
        self.user = get_user_model().objects.create_superuser(
            username="acceptance-admin", password=self.password)
        self.group = Group.objects.create(name="Password change required")
        self.user.groups.add(self.group)

    def test_anonymous_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sign in")

    def test_health_database(self):
        response = self.client.get(reverse("health"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_login_and_mandatory_password_change(self):
        response = self.client.post(reverse("login"), {
            "username": self.user.username, "password": self.password}, secure=True)
        self.assertRedirects(response, reverse("mfa_challenge"), fetch_redirect_response=False)
        from config import mfa
        from config.catalog.models import MFATicket
        import pyotp
        self.client.post(reverse("mfa_challenge"), {"action":"totp_setup"}, secure=True)
        ticket = MFATicket.objects.get(pk=self.client.session[mfa.TICKET_KEY])
        self.client.post(reverse("mfa_challenge"), {"action":"totp_enroll","code":pyotp.TOTP(mfa.decrypt_secret(ticket.pending_totp)).now()}, secure=True)
        self.assertRedirects(self.client.get(reverse("dashboard"), secure=True),
                             reverse("change_password"), fetch_redirect_response=False)
        replacement = "Replacement-test-only!942"
        response = self.client.post(reverse("change_password"), {
            "old_password": self.password, "new_password1": replacement,
            "new_password2": replacement}, secure=True)
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(replacement))
        self.assertFalse(self.user.groups.filter(pk=self.group.pk).exists())
        self.assertEqual(self.client.get(reverse("dashboard"), secure=True, follow=True).status_code, 200)

    def test_invalid_password_preserves_restriction(self):
        force_mfa_login(self.client, self.user)
        self.client.post(reverse("change_password"), {
            "old_password": self.password, "new_password1": "123",
            "new_password2": "123"}, secure=True)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))
        self.assertTrue(self.user.groups.filter(pk=self.group.pk).exists())

    def test_logout_requires_post(self):
        force_mfa_login(self.client, self.user)
        self.assertEqual(self.client.get(reverse("logout"), secure=True).status_code, 405)
        self.assertEqual(self.client.post(reverse("logout"), secure=True).status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse("login"), {
            "username": self.user.username, "password": self.password}, secure=True)
        self.assertEqual(response.status_code, 403)
