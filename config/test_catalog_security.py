from config.test_mfa import force_mfa_login
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from config.catalog.models import Notification, OrganizationalScope, VendorProfile
from config.catalog.reports import safe_cell

class CatalogSecurityTests(TestCase):
    def setUp(self):
        self.vendor=get_user_model().objects.create_user(username="vendor-test")
        self.vendor.groups.add(Group.objects.get_or_create(name="Vendor")[0])
        self.purchase=get_user_model().objects.create_user(username="purchase-test")
        self.purchase.groups.add(Group.objects.get_or_create(name="Purchase")[0])
        OrganizationalScope.objects.create(user=self.purchase, unrestricted=True)
        VendorProfile.objects.create(user=self.vendor, business_name="Test", contact_person="Test", phone="123", address="Synthetic")

    def test_vendor_cannot_access_reports_or_activity(self):
        force_mfa_login(self.client, self.vendor)
        for name in ("reports","admin_activity","review_queue"):
            self.assertEqual(self.client.get(reverse(name),secure=True).status_code,403)

    def test_purchase_can_access_reports_not_admin_activity(self):
        force_mfa_login(self.client, self.purchase)
        self.assertEqual(self.client.get(reverse("reports"),secure=True).status_code,200)
        self.assertEqual(self.client.get(reverse("admin_activity"),secure=True).status_code,403)

    def test_notification_isolation(self):
        own=Notification.objects.create(recipient=self.vendor,message="Own message")
        other=Notification.objects.create(recipient=self.purchase,message="Private message")
        force_mfa_login(self.client, self.vendor)
        response=self.client.get(reverse("notifications"),secure=True)
        self.assertContains(response,"Own message")
        self.assertNotContains(response,"Private message")
        self.assertEqual(self.client.get(reverse("notifications_read"),secure=True).status_code,405)
        self.client.post(reverse("notifications_read"),secure=True)
        own.refresh_from_db()
        other.refresh_from_db()
        self.assertTrue(own.read)
        self.assertFalse(other.read)

    def test_csv_formula_escape(self):
        for value in ("=1+1"," +1","@SUM(1)","\ttext","\rtext"):
            self.assertTrue(safe_cell(value).startswith("'"))
