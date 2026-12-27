"""SRM-022: generated vendor codes, protected identity and concurrent onboarding."""
import csv
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import DatabaseError, IntegrityError, close_old_connections, connection, connections, transaction
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from config.catalog.models import Master, Product, VendorProfile
from config.test_mfa import force_mfa_login


def code(pk):
    return f"VND-{pk:08d}"


def onboarding(index):
    return {"username":f"code-vendor-{index}", "name":"Synthetic Contact", "role":"Vendor",
            "password":"Synthetic-credential!482", "business_name":"Same business name",
            "phone":"123456789", "mode":"both", "vendor_code":"VND-FORGED"}


class VendorCodeTests(TestCase):
    def setUp(self):
        self.admin=get_user_model().objects.create_superuser("code-admin")
        force_mfa_login(self.client,self.admin)
        self.route=reverse("manage_accounts")

    def create(self, i):
        self.assertEqual(self.client.post(self.route,onboarding(i),secure=True).status_code,302)
        return VendorProfile.objects.get(user__username=f"code-vendor-{i}")

    def test_codes_generated_unique_and_read_only_on_portal(self):
        one,two=self.create(1),self.create(2)
        self.assertEqual(one.vendor_code,code(one.pk))
        self.assertEqual(two.vendor_code,code(two.pk))
        self.assertNotEqual(one.vendor_code,two.vendor_code)
        self.assertContains(self.client.get(self.route,secure=True),one.vendor_code)
        data={"operation":"profile","user_id":one.user_id,"business_name":"Renamed",
              "contact_person":"Contact","phone":"123","mode":"direct","vendor_code":two.vendor_code}
        self.assertEqual(self.client.post(self.route,data,secure=True).status_code,302)
        one.refresh_from_db()
        self.assertEqual(one.vendor_code,code(one.pk))
        self.assertEqual(one.business_name,"Renamed")
        self.assertEqual(self.client.post(reverse("toggle_account",args=[one.user_id]),{"action":"suspend"},secure=True).status_code,302)
        one.refresh_from_db()
        self.assertEqual(one.vendor_code,code(one.pk))
        self.assertFalse(one.active)

    def test_database_rejects_code_owner_pk_and_delete_modifications(self):
        one,two=self.create(1),self.create(2)
        # Django ignores writes to generated fields; the database itself
        # also rejects an explicit non-default assignment through raw SQL.
        VendorProfile.objects.filter(pk=one.pk).update(vendor_code=two.vendor_code)
        one.refresh_from_db()
        self.assertEqual(one.vendor_code,code(one.pk))
        for value in (two.vendor_code,"VND-FORGED"):
            with self.assertRaises(DatabaseError),transaction.atomic(),connection.cursor() as cursor:
                cursor.execute("UPDATE catalog_vendorprofile SET vendor_code=%s WHERE id=%s",[value,one.pk])
        for operation in (
            lambda: VendorProfile.objects.filter(pk=one.pk).update(id=one.pk+1000),
            lambda: VendorProfile.objects.filter(pk=one.pk).update(user_id=self.admin.pk),
            lambda: VendorProfile.objects.filter(pk=one.pk).delete(),
        ):
            with self.assertRaises(DatabaseError),transaction.atomic():
                operation()
        one.refresh_from_db()
        self.assertEqual(one.vendor_code,code(one.pk))
        self.assertEqual(one.user.username,"code-vendor-1")
        with self.assertRaises(IntegrityError),transaction.atomic():
            VendorProfile.objects.create(pk=one.pk,user=self.admin,business_name="Duplicate",
                                         contact_person="Contact",phone="123")

    def test_large_id_and_bulk_generation_no_truncation(self):
        users=[get_user_model().objects.create_user(f"bulk-code-{i}") for i in range(2)]
        profiles=VendorProfile.objects.bulk_create([
            VendorProfile(id=100000001+i,user=user,business_name="Bulk",contact_person="Contact",phone="123")
            for i,user in enumerate(users)
        ])
        self.assertEqual([p.vendor_code for p in profiles],["VND-100000001","VND-100000002"])
        self.assertEqual(len(set(p.vendor_code for p in profiles)),2)
        with self.assertRaises(IntegrityError),transaction.atomic():
            VendorProfile.objects.create(pk=-1,user=self.admin,business_name="Invalid",
                                         contact_person="Contact",phone="123")

    def test_vendor_own_code_only_and_report_distinguishes_same_names(self):
        one,two=self.create(1),self.create(2)
        one.user.groups.remove(Group.objects.get(name="Password change required"))
        vendor=Client()
        vendor.force_login(one.user)
        response=vendor.get(reverse("vendor_workspace"),secure=True)
        self.assertContains(response,one.vendor_code)
        self.assertNotContains(response,two.vendor_code)
        self.assertEqual(vendor.get(self.route,secure=True).status_code,403)
        masters={k:Master.objects.filter(kind=k).first() or Master.objects.create(kind=k,name="Code test")
                 for k in ("category","fabric","design","colour")}
        for p in (one,two):
            Product.objects.create(vendor=p,photo=b"synthetic",quantity=1,price=10,lead_days=1,
                                   status="submitted",**masters)
        response=self.client.get(reverse("reports"),{"format":"csv"},secure=True)
        self.assertEqual(response.status_code,200)
        rows=list(csv.reader(response.content.decode().splitlines()))
        vendor_rows=[r for r in rows if r[0]=="Vendor"]
        self.assertEqual(len(vendor_rows),2)
        self.assertEqual({r[1] for r in vendor_rows},{str(one),str(two)})
        self.assertTrue(all(r[2]=="1" for r in vendor_rows))
        self.assertContains(self.client.get(reverse("review_queue"),secure=True),two.vendor_code)


class ConcurrentVendorCodeTests(TransactionTestCase):
    def test_parallel_portal_onboarding_allocates_distinct_codes(self):
        admin=get_user_model().objects.create_superuser("parallel-code-admin")
        clients=[Client() for _ in range(4)]
        for client in clients:
            force_mfa_login(client,admin)
        barrier=Barrier(len(clients))

        def worker(i):
            close_old_connections()
            try:
                barrier.wait(timeout=15)
                status=clients[i].post(reverse("manage_accounts"),onboarding(i),secure=True).status_code
                profile=VendorProfile.objects.get(user__username=f"code-vendor-{i}")
                return status,profile.pk,profile.vendor_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(clients)) as pool:
            results=list(pool.map(worker,range(len(clients))))
        self.assertEqual([r[0] for r in results],[302]*len(clients))
        self.assertEqual(len({r[2] for r in results}),len(clients))
        self.assertTrue(all(value==code(pk) for _,pk,value in results))
        self.assertEqual(VendorProfile.objects.count(),len(clients))
