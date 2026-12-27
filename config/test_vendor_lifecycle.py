import time
import hashlib
import pyotp
from importlib import import_module
from unittest.mock import patch
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse
from django.db import connection
from config import mfa
from config.catalog.models import VendorProfile, Product, Master, Decision, Allocation, AuditEvent, SessionControl, PortalSession, PrivateDocument, MFAState
from config.test_mfa import force_mfa_login

ADMIN = "Synthetic-admin-credential!701"
OLD = "Synthetic-vendor-initial!298"
NEW = "Synthetic-vendor-replacement!719"


class VendorLifecycleTests(TestCase):
    def setUp(self):
        self.admin=get_user_model().objects.create_superuser("lifecycle-admin",password=ADMIN)
        force_mfa_login(self.client,self.admin)
        session=self.client.session
        session[mfa.RECENT_KEY]=int(time.time())
        session.save()
        self.data={"username":"Lifecycle-Vendor","name":"Contact","role":"Vendor","password":OLD,
                   "business_name":"Synthetic Textiles","phone":"1234567890","mode":"both"}
        self.route=reverse("manage_accounts")
        self.assertEqual(self.client.post(self.route,self.data,secure=True).status_code,302)
        self.user=get_user_model().objects.get(username="lifecycle-vendor")
        self.profile=VendorProfile.objects.get(user=self.user)
        self.toggle=reverse("toggle_account",args=[self.user.pk])

    def login(self,client,password=OLD):
        return client.post(reverse("login"),{"username":self.user.username,"password":password},secure=True)

    def edit(self, **extra):
        data={"operation":"profile","user_id":self.user.pk,"business_name":"Updated Textiles",
              "contact_person":"Updated Contact","phone":"1234567890","mode":"direct"}
        data.update(extra)
        return self.client.post(self.route,data,secure=True)

    def reset(self,password=NEW):
        return self.client.post(self.route,{"operation":"reset","user_id":self.user.pk,
                    "password":password,"admin_password":ADMIN,"identity_confirmed":"yes"},secure=True)

    def test_lifecycle_history_and_sessions(self):
        self.user.groups.remove(Group.objects.get(name="Password change required"))
        vendor_client=Client()
        self.assertEqual(self.login(vendor_client).status_code,302)
        masters={k:Master.objects.filter(kind=k).first() or Master.objects.create(kind=k,name="Lifecycle") for k in ("category","fabric","design","colour")}
        product=Product.objects.create(vendor=self.profile,photo=b"synthetic",quantity=5,price=10,lead_days=1,status="approved",**masters)
        decision=Decision.objects.create(product=product,actor=self.admin,previous="submitted",decision="approved")
        allocation=Allocation.objects.create(product=product,actor=self.admin,mode="central",quantities={"A":2},total=2,value=20,confirmed=True)
        content=b"historical document"
        document=PrivateDocument.objects.create(vendor=self.profile,uploaded_by=self.user,title="Evidence",media_type="application/pdf",size=len(content),sha256=hashlib.sha256(content).hexdigest(),content=content)
        for action in ("suspend","suspend",""):
            self.assertEqual(self.client.post(self.toggle,{"action":action} if action else {},secure=True).status_code,302)
        self.user.refresh_from_db();self.profile.refresh_from_db()
        self.assertFalse(self.user.is_active or self.profile.active or self.user.has_usable_password())
        self.assertEqual(AuditEvent.objects.filter(target=self.user,action="account_disabled").count(),1)
        self.assertFalse(PortalSession.objects.filter(user=self.user,revoked__isnull=True).exists())
        self.assertIn(self.login(Client()).status_code,(200,403))
        self.assertEqual(self.client.post(self.toggle,{"action":"activate"},secure=True).status_code,409)
        self.assertEqual(self.edit(active="on",user=self.admin.pk).status_code,302)
        self.profile.refresh_from_db();self.user.refresh_from_db()
        self.assertFalse(self.profile.active or self.user.is_active)
        self.assertEqual(self.profile.user_id,self.user.pk)
        self.assertEqual(self.user.first_name,"Updated Contact")
        self.assertEqual(self.reset().status_code,302)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertTrue(self.user.check_password(NEW))
        for _ in range(2):
            self.assertEqual(self.client.post(self.toggle,{"action":"activate"},secure=True).status_code,302)
        self.user.refresh_from_db();self.profile.refresh_from_db()
        self.assertTrue(self.user.is_active and self.profile.active)
        self.assertEqual(self.profile.vendor_code,f"VND-{self.profile.pk:08d}")
        self.assertEqual(AuditEvent.objects.filter(target=self.user,action="account_enabled").count(),1)
        self.assertEqual(self.login(Client(),OLD).status_code,200)
        self.assertEqual(self.login(Client(),NEW).status_code,302)
        vendor_client.get(reverse("dashboard"),secure=True)
        self.assertNotIn("_auth_user_id",vendor_client.session)
        product.refresh_from_db();decision.refresh_from_db();allocation.refresh_from_db()
        self.assertEqual(product.vendor_id,self.profile.pk)
        self.assertEqual((product.status,decision.decision,allocation.total),("approved","approved",2))
        document.refresh_from_db()
        self.assertEqual((document.vendor_id, document.uploaded_by_id, bytes(document.content)),(self.profile.pk,self.user.pk,content))

    def test_duplicate_validation_and_transaction_rollback(self):
        self.client.post(self.route,{**self.data,"username":"LIFECYCLE-VENDOR"},secure=True)
        self.assertEqual(get_user_model().objects.filter(username__iexact="lifecycle-vendor").count(),1)
        with patch("config.user_management.activity_audit.account",side_effect=RuntimeError("synthetic rollback")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.route,{**self.data,"username":"rollback-vendor"},secure=True)
        self.assertFalse(get_user_model().objects.filter(username="rollback-vendor").exists())
        self.assertFalse(VendorProfile.objects.filter(user__username="rollback-vendor").exists())

    def test_profile_repair_is_not_activation(self):
        # Simulate a legacy user that never had a profile; deleting an issued
        # vendor identity is no longer permitted under SRM-022.
        self.user=get_user_model().objects.create_user("missing-legacy-profile",password=OLD)
        self.user.groups.add(Group.objects.get(name="Vendor"))
        self.toggle=reverse("toggle_account",args=[self.user.pk])
        self.assertEqual(self.login(Client()).status_code,200)
        self.assertEqual(self.client.post(self.toggle,{"action":"activate"},secure=True).status_code,409)
        self.assertEqual(self.edit().status_code,302)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active or self.user.has_usable_password())
        self.assertFalse(VendorProfile.objects.get(user=self.user).active)

    def test_permissions_https_and_malformed_requests(self):
        self.assertEqual(self.client.post(self.toggle,{"action":"suspend"}).status_code,403)
        self.assertEqual(self.client.post(self.toggle,{"action":"unknown"},secure=True).status_code,400)
        self.assertEqual(self.edit(user_id="bad").status_code,400)
        self.assertEqual(self.client.post(self.route,{"operation":"delete"},secure=True).status_code,400)
        self.user.groups.remove(Group.objects.get(name="Password change required"))
        other=Client();other.force_login(self.user)
        self.assertEqual(other.post(self.toggle,{"action":"suspend"},secure=True).status_code,403)
        self.assertEqual(self.client.post(reverse("toggle_account",args=[self.admin.pk]),{"action":"suspend"},secure=True).status_code,404)

    def test_legacy_reconciliation_preserves_disabled_identity(self):
        self.profile.active=False;self.profile.save(update_fields=["active"])
        unchanged=get_user_model().objects.create_user("legacy-disabled",password=OLD,is_active=False)
        unchanged.groups.add(Group.objects.get(name="Vendor"))
        disabled_profile=VendorProfile.objects.create(user=unchanged,business_name="Legacy",contact_person="Contact",phone="123",active=False)
        missing=get_user_model().objects.create_user("legacy-missing",password=OLD)
        missing.groups.add(Group.objects.get(name="Vendor"))
        with connection.schema_editor(atomic=False) as editor:
            import_module("config.catalog.migrations.0022_vendor_lifecycle").reconcile(apps,editor)
        self.user.refresh_from_db();self.profile.refresh_from_db()
        self.assertFalse(self.user.is_active or self.profile.active or self.user.has_usable_password())
        self.assertTrue(SessionControl.objects.get(user=self.user).reject_legacy)
        self.assertEqual(self.profile.user_id,self.user.pk)
        unchanged.refresh_from_db();disabled_profile.refresh_from_db();missing.refresh_from_db()
        self.assertFalse(unchanged.is_active or disabled_profile.active or missing.is_active)
        self.assertTrue(unchanged.check_password(OLD))
        self.assertFalse(missing.has_usable_password())

    def test_pending_mfa_cannot_complete_for_inactive_profile(self):
        secret=pyotp.random_base32()
        MFAState.objects.create(user=self.user,totp_secret=mfa.encrypt_secret(secret))
        c=Client()
        self.assertRedirects(self.login(c),reverse("mfa_challenge"),fetch_redirect_response=False)
        self.profile.active=False
        self.profile.save(update_fields=["active"])
        self.assertEqual(c.post(reverse("mfa_challenge"),{"action":"totp","code":pyotp.TOTP(secret).now()},secure=True).status_code,403)
        self.assertNotIn("_auth_user_id",c.session)

    def test_conflicting_roles_fail_closed(self):
        self.user.groups.add(Group.objects.get(name="Purchase"))
        self.assertEqual(self.login(Client()).status_code,200)
        self.assertEqual(self.edit().status_code,403)
        self.assertEqual(self.client.post(self.toggle,{"action":"suspend"},secure=True).status_code,403)
