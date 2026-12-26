from config.test_mfa import force_mfa_login
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from config.catalog.models import VendorProfile

class UnifiedVendorTests(TestCase):
    def test_create_and_disable_vendor(self):
        admin=get_user_model().objects.create_superuser(username="unified-admin")
        force_mfa_login(self.client, admin)
        data={"username":"new-vendor","name":"Contact","role":"Vendor","password":"Temporary!8734Long","business_name":"Example Textiles","phone":"1234567890","mode":"both"}
        self.assertEqual(self.client.post(reverse("manage_accounts"),data,secure=True).status_code,302)
        user=get_user_model().objects.get(username="new-vendor")
        profile=VendorProfile.objects.get(user=user)
        self.assertTrue(user.is_active and profile.active)
        self.assertEqual(profile.mode,"both")
        self.assertTrue(user.groups.filter(name="Password change required").exists())
        self.client.post(reverse("toggle_account",args=[user.pk]),secure=True)
        user.refresh_from_db()
        profile.refresh_from_db()
        self.assertFalse(user.is_active or profile.active)

    def test_missing_business_details_do_not_create_account(self):
        admin=get_user_model().objects.create_superuser(username="unified-admin")
        force_mfa_login(self.client, admin)
        self.client.post(reverse("manage_accounts"),{"username":"incomplete","name":"Contact","role":"Vendor","password":"Temporary!8734Long"},secure=True)
        self.assertFalse(get_user_model().objects.filter(username="incomplete").exists())
