import io
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, connection, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from config import audit
from config.audit_format import envelope
from config.catalog.models import (AuditHead, AuditLedger, AuditEvent, LoginSecurityEvent,
    Master, Product, VendorProfile, OrganizationalScope)
from config.test_mfa import force_mfa_login


class CentralAuditTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username="ledger-admin")
        self.user = get_user_model().objects.create_user(username="ledger-user")
        self.first = audit.account(self.admin, self.user, "account_created")

    def test_chain_and_cli_checkpoint(self):
        audit.login_event("password_rejected", "a"*64, "b"*64)
        self.assertTrue(audit.verify((self.first.sequence,self.first.digest))[0])
        output = io.StringIO()
        call_command("verify_audit", expected_head=f"{self.first.sequence}:{self.first.digest}", stdout=output)
        self.assertIn("Verified", output.getvalue())
        with self.assertRaises(CommandError):
            call_command("verify_audit", expected_head=f"{self.first.sequence}:{'f'*64}")

    def test_ordinary_mutations_blocked(self):
        audit.login_event("password_rejected", "a"*64, "b"*64)
        for model in (AuditLedger, LoginSecurityEvent, AuditEvent):
            for op in ("update", "delete"):
                with self.assertRaises(DatabaseError), transaction.atomic():
                    rows = model.objects.all()
                    if op=="delete":
                        rows.delete()
                    else:
                        field = {AuditLedger:"digest", LoginSecurityEvent:"kind", AuditEvent:"action"}[model]
                        rows.update(**{field:"altered"})
        self.assertTrue(audit.verify()[0])

    def test_privileged_payload_tamper_detected_and_append_fails(self):
        with connection.cursor() as c:
            c.execute("ALTER TABLE catalog_auditledger DISABLE TRIGGER catalog_ledger_immutable")
        try:
            AuditLedger.objects.filter(pk=self.first.pk).update(payload={"event":"forged"})
        finally:
            with connection.cursor() as c:
                c.execute("ALTER TABLE catalog_auditledger ENABLE TRIGGER catalog_ledger_immutable")
        self.assertFalse(audit.verify()[0])
        count=AuditEvent.objects.count()
        with self.assertRaises(RuntimeError):
            audit.account(self.admin,self.user,"account_disabled")
        self.assertEqual(AuditEvent.objects.count(),count)

    def test_tail_truncation_and_rollback_checkpoint(self):
        second=audit.account(self.admin,self.user,"account_enabled")
        with connection.cursor() as c:
            c.execute("ALTER TABLE catalog_auditledger DISABLE TRIGGER catalog_ledger_immutable")
        try:
            AuditLedger.objects.filter(pk=second.pk).delete()
        finally:
            with connection.cursor() as c:
                c.execute("ALTER TABLE catalog_auditledger ENABLE TRIGGER catalog_ledger_immutable")
        self.assertFalse(audit.verify()[0])
        AuditHead.objects.update(sequence=self.first.sequence,digest=self.first.digest)
        self.assertTrue(audit.verify()[0])
        self.assertFalse(audit.verify((second.sequence,second.digest))[0])

    def test_configurable_audit_access_and_vendor_boundary(self):
        role=Group.objects.create(name="Portal: Auditor")
        perm=Permission.objects.get(content_type__app_label="catalog",codename="portal_audit_read")
        role.permissions.add(perm)
        self.user.groups.add(role)
        scope=OrganizationalScope.objects.create(user=self.user,unrestricted=True)
        self.client.force_login(self.user)
        url=reverse("admin_activity")
        self.assertContains(self.client.get(url,secure=True),"Central activity ledger")
        scope.unrestricted=False
        scope.save()
        self.assertEqual(self.client.get(url,secure=True).status_code,403)
        scope.unrestricted=True
        scope.save()
        self.user.groups.add(Group.objects.get_or_create(name="Vendor")[0])
        self.assertEqual(self.client.get(url,secure=True).status_code,403)
        self.user.groups.remove(Group.objects.get(name="Vendor"))
        role.permissions.remove(perm)
        self.assertEqual(self.client.get(url,secure=True).status_code,403)

    def test_product_decision_and_allocation(self):
        self.user.groups.add(Group.objects.get_or_create(name="Vendor")[0])
        vendor=VendorProfile.objects.create(user=self.user,business_name="Test",contact_person="Test",phone="123",address="Test")
        masters={k:Master.objects.filter(kind=k,active=True).first() or Master.objects.create(kind=k,name="Sample") for k in ("category","fabric","design","colour")}
        shop=Master.objects.filter(kind="showroom",active=True).first() or Master.objects.create(kind="showroom",name="Sample")
        self.client.force_login(self.user)
        image=io.BytesIO()
        Image.new("RGB",(12,12)).save(image,format="PNG")
        payload={k:v.pk for k,v in masters.items()}
        payload.update(quantity=4,price="12.34",lead_days=2,action="submit",photo=SimpleUploadedFile("test.png",image.getvalue(),content_type="image/png"))
        response=self.client.post(reverse("product_new"),payload,secure=True)
        self.assertEqual(response.status_code,302)
        product=Product.objects.get(vendor=vendor)
        force_mfa_login(self.client,self.admin)
        self.assertEqual(self.client.post(reverse("review_detail",args=[product.pk]),{"expected":0,"decision":"approved","remarks":"secret test remarks"},secure=True).status_code,302)
        data={"shop_"+str(s.pk):int(s.pk==shop.pk) for s in Master.objects.filter(kind="showroom",active=True)}
        data.update(mode="central",expected=0,action="confirm")
        self.assertEqual(self.client.post(reverse("allocate_product",args=[product.pk]),data,secure=True).status_code,302)
        rows=list(AuditLedger.objects.filter(payload__target_id=str(product.pk)).order_by("sequence").values_list("payload",flat=True))
        self.assertEqual([r["event"] for r in rows],["product_submitted","product_decision","allocation_confirmed"])
        self.assertNotIn("secret test remarks",str(rows))
        self.assertNotIn("12.34",str(rows))
        self.assertTrue(audit.verify()[0])


class ConcurrentAuditTests(TransactionTestCase):
    def test_parallel_writers(self):
        barrier=Barrier(4)
        def worker(i):
            try:
                barrier.wait(timeout=15)
                return audit.append(envelope("test_event",None,"test",i,timezone.now())).sequence
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=4) as pool:
            sequences=list(pool.map(worker,range(4)))
        self.assertEqual(len(set(sequences)),4)
        self.assertTrue(audit.verify()[0])
