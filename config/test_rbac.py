from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.urls import reverse
from config.rbac import permitted
class RBACTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user("rbac-user")
        self.role=Group.objects.create(name="Portal: Test")
        self.role.permissions.add(Permission.objects.get(content_type__app_label="catalog",codename="portal_reports_read"))
        self.user.groups.add(self.role)
        from config.catalog.models import OrganizationalScope
        OrganizationalScope.objects.create(user=self.user,unrestricted=True)
    def test_report_only(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("reports")).status_code,200)
        self.assertEqual(self.client.get(reverse("review_queue")).status_code,403)
        self.assertEqual(self.client.get(reverse("manage_roles")).status_code,403)
        self.assertEqual(self.client.get(reverse("admin_activity")).status_code,403)
    def test_vendor_boundary(self):
        self.user.groups.add(Group.objects.get_or_create(name="Vendor")[0])
        self.assertFalse(permitted(self.user,"reports_read"))
    def test_revocation(self):
        self.client.force_login(self.user)
        self.user.groups.remove(self.role)
        self.assertEqual(self.client.get(reverse("reports")).status_code,403)
    def test_legacy_purchase(self):
        self.user.groups.add(Group.objects.get(name="Purchase"))
        self.assertTrue(permitted(self.user,"review_decide"))
        self.assertTrue(permitted(self.user,"allocation_write"))
        self.assertFalse(permitted(self.user,"audit_read"))
    def test_disabled(self):
        self.user.is_active=False
        self.assertFalse(permitted(self.user,"reports_read"))
