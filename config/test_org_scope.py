from config.test_mfa import force_mfa_login
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse
from config.catalog.models import OrganizationalScope, Master, Department
from config.rbac import permitted
class ScopeTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user("scope-user")
        self.user.groups.add(Group.objects.get(name="Purchase"))
        self.scope=OrganizationalScope.objects.create(user=self.user)
        self.scope.showrooms.add(Master.objects.filter(kind="showroom").first() or Master.objects.create(kind="showroom",name="Test showroom",code="TEST"))
        self.scope.departments.add(Department.objects.create(name="Purchase"))
        force_mfa_login(self.client, self.user)
    def test_restricted_global_routes(self):
        for name in ("reports","review_queue","admin_activity","manage_scopes"):
            self.assertEqual(self.client.get(reverse(name)).status_code,403)
    def test_unrestricted_preserves_role(self):
        self.scope.unrestricted=True
        self.scope.save()
        self.assertTrue(permitted(self.user,"review_read"))
        self.assertFalse(permitted(self.user,"audit_read"))
    def test_no_scope_denies(self):
        self.scope.delete()
        self.assertFalse(permitted(self.user,"review_read"))
    def test_vendor_never_global(self):
        self.scope.unrestricted=True
        self.scope.save()
        self.user.groups.add(Group.objects.get_or_create(name="Vendor")[0])
        self.assertFalse(permitted(self.user,"review_read"))
