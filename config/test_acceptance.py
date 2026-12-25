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
        self.assertRedirects(response, reverse("login") + "?next=/",
                             fetch_redirect_response=False)

    def test_health_database(self):
        response = self.client.get(reverse("health"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_login_and_mandatory_password_change(self):
        response = self.client.post(reverse("login"), {
            "username": self.user.username, "password": self.password}, secure=True)
        self.assertEqual(response.status_code, 302)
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
        self.assertEqual(self.client.get(reverse("dashboard"), secure=True).status_code, 200)

    def test_invalid_password_preserves_restriction(self):
        self.client.force_login(self.user)
        self.client.post(reverse("change_password"), {
            "old_password": self.password, "new_password1": "123",
            "new_password2": "123"}, secure=True)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))
        self.assertTrue(self.user.groups.filter(pk=self.group.pk).exists())

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("logout"), secure=True).status_code, 405)
        self.assertEqual(self.client.post(reverse("logout"), secure=True).status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse("login"), {
            "username": self.user.username, "password": self.password}, secure=True)
        self.assertEqual(response.status_code, 403)
