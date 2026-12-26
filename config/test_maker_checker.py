"""Synthetic authorization requests on actual protected routes."""
import time
from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import DatabaseError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from config import audit, approvals, mfa
from config.catalog.models import ApprovalRequest, ApprovalEvent, AuditLedger, OrganizationalScope, Department, Master
from config.test_mfa import force_mfa_login

PASSWORD="Synthetic-admin-only!943"


class MakerCheckerTests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.maker=U.objects.create_superuser("maker",password=PASSWORD)
        self.checker=U.objects.create_superuser("checker",password=PASSWORD)
        self.third=U.objects.create_superuser("third",password=PASSWORD)
        self.target=U.objects.create_user("target")
        self.group=Group.objects.create(name="Portal: Synthetic")
        self.perm=Permission.objects.get(content_type__app_label="catalog",codename="portal_reports_read")
        self.group.permissions.add(self.perm)
        self.role_url=reverse("manage_roles")
        self.scope_url=reverse("manage_scopes")
        self.session(self.maker)

    def session(self,user,client=None,recent=True):
        c=client or self.client
        c.logout()
        force_mfa_login(c,user)
        if recent:
            s=c.session
            s[mfa.RECENT_KEY]=int(time.time())
            s.save()
        return c

    def confirmation(self):
        return {"admin_password":PASSWORD,"identity_confirmed":"yes","reason":"Synthetic confidential rationale"}

    def role(self,**overrides):
        data={**self.confirmation(),"checker":self.checker.pk,"name":"New role","permissions":[self.perm.pk]}
        data.update(overrides)
        return self.client.post(self.role_url,data,secure=True)

    def assignment(self,action="grant",**overrides):
        data={**self.confirmation(),"checker":self.checker.pk,"operation":"assign","user":self.target.pk,"role":self.group.pk,"action":action}
        data.update(overrides)
        return self.client.post(self.role_url,data,secure=True)

    def decide(self,row,decision="approve",client=None,**overrides):
        data={**self.confirmation(),"decision":decision}
        data.update(overrides)
        return (client or self.client).post(reverse("approval_detail",args=[row.pk]),data,secure=True)

    def test_role_proposal_requires_checker_and_executes_once(self):
        self.assertEqual(self.role().status_code,302)
        row=ApprovalRequest.objects.get()
        self.assertFalse(Group.objects.filter(name="Portal: New role").exists())
        self.assertEqual(self.decide(row).status_code,403)
        self.session(self.third)
        self.assertEqual(self.decide(row).status_code,403)
        self.session(self.checker)
        self.assertContains(self.client.get(reverse("approval_detail",args=[row.pk]),secure=True),"New role")
        self.assertEqual(self.decide(row).status_code,302)
        row.refresh_from_db()
        self.assertEqual(row.status,"executed")
        self.assertEqual(row.decided_by,self.checker)
        self.assertEqual(list(Group.objects.get(name="Portal: New role").permissions.all()),[self.perm])
        self.assertEqual(self.decide(row).status_code,403)
        self.assertEqual(row.history.count(),2)
        self.assertNotIn("Synthetic confidential rationale", str(list(AuditLedger.objects.values_list("payload",flat=True))))
        self.assertTrue(audit.verify()[0])

    def test_membership_grant_and_revoke_direct_routes_protected(self):
        self.assertEqual(self.assignment().status_code,302)
        row=ApprovalRequest.objects.get()
        self.assertFalse(self.target.groups.filter(pk=self.group.pk).exists())
        self.session(self.checker)
        self.assertEqual(self.decide(row).status_code,302)
        self.assertTrue(self.target.groups.filter(pk=self.group.pk).exists())
        self.session(self.maker)
        self.assertEqual(self.assignment("revoke").status_code,302)
        row=ApprovalRequest.objects.get(status="pending")
        self.assertTrue(self.target.groups.filter(pk=self.group.pk).exists())
        self.session(self.checker)
        self.assertEqual(self.decide(row).status_code,302)
        self.assertFalse(self.target.groups.filter(pk=self.group.pk).exists())

    def test_scope_increase_only_after_approval(self):
        shop=Master.objects.filter(kind="showroom").first() or Master.objects.create(kind="showroom",name="Synthetic shop")
        department=Department.objects.create(name="Synthetic department")
        data={**self.confirmation(),"checker":self.checker.pk,"user":self.target.pk,"unrestricted":"on","showrooms":[shop.pk],"departments":[department.pk]}
        self.assertEqual(self.client.post(self.scope_url,data,secure=True).status_code,302)
        row=ApprovalRequest.objects.get()
        self.assertFalse(OrganizationalScope.objects.filter(user=self.target).exists())
        self.session(self.checker)
        self.assertEqual(self.decide(row).status_code,302)
        scope=OrganizationalScope.objects.get(user=self.target)
        self.assertTrue(scope.unrestricted)
        self.assertEqual(list(scope.showrooms.all()),[shop])
        self.assertEqual(list(scope.departments.all()),[department])

    def test_stale_role_membership_and_role_definition(self):
        self.assertEqual(self.assignment().status_code,302)
        row=ApprovalRequest.objects.get()
        self.group.permissions.clear()
        self.session(self.checker)
        self.assertEqual(self.decide(row).status_code,409)
        self.assertFalse(self.target.groups.filter(pk=self.group.pk).exists())
        self.session(self.maker)
        self.assertEqual(self.role(name="Synthetic").status_code,302)
        other=ApprovalRequest.objects.exclude(pk=row.pk).get()
        self.target.groups.add(self.group)
        self.session(self.checker)
        self.assertEqual(self.decide(other).status_code,409)
        self.assertFalse(self.group.permissions.exists())

    def test_reject_cancel_expiry_and_invalid_checker(self):
        self.assertEqual(self.role(checker=self.maker.pk).status_code,400)
        self.assertEqual(self.role(checker=self.target.pk).status_code,400)
        self.assertEqual(self.role().status_code,302)
        row=ApprovalRequest.objects.get()
        self.session(self.checker)
        with patch("config.approvals.timezone") as clock:
            clock.now.return_value=row.expires+timedelta(seconds=1)
            self.assertEqual(self.decide(row).status_code,409)
        self.assertEqual(self.decide(row,"reject").status_code,302)
        self.session(self.maker)
        self.assertEqual(self.role().status_code,302)
        other=ApprovalRequest.objects.get(status="pending")
        self.assertEqual(self.decide(other,"cancel").status_code,302)
        self.assertFalse(Group.objects.filter(name="Portal: New role").exists())

    def test_eligibility_rechecked(self):
        self.assertEqual(self.assignment().status_code,302)
        row=ApprovalRequest.objects.get()
        self.target.groups.add(Group.objects.get_or_create(name="Vendor")[0])
        self.session(self.checker)
        self.assertEqual(self.decide(row).status_code,409)
        self.target.groups.remove(Group.objects.get(name="Vendor"))
        self.maker.is_active=False
        self.maker.save()
        self.assertEqual(self.decide(row).status_code,409)
        self.assertFalse(self.target.groups.filter(pk=self.group.pk).exists())

    def test_mfa_csrf_and_legacy_route_no_bypass(self):
        self.session(self.maker,recent=False)
        self.assertEqual(self.role().status_code,403)
        self.session(self.maker)
        self.assertEqual(self.role(admin_password="wrong").status_code,403)
        self.assertEqual(self.client.post(self.role_url,{"name":"Bypass","permissions":[self.perm.pk]},secure=True).status_code,400)
        self.assertEqual(self.client.post(self.scope_url,{"user":self.target.pk,"unrestricted":"on"},secure=True).status_code,400)
        csrf=self.session(self.maker,Client(enforce_csrf_checks=True))
        self.assertEqual(csrf.post(self.role_url,{"name":"Bypass"},secure=True).status_code,403)
        self.assertEqual(self.client.get(reverse("approval_queue")).status_code,403)
        self.client.force_login(self.target)
        self.assertEqual(self.client.get(reverse("approval_queue"),secure=True).status_code,403)
        self.assertFalse(ApprovalRequest.objects.exists())

    def test_audit_failure_rollback_and_immutable_records(self):
        with patch("config.approvals.audit.append",side_effect=RuntimeError("ledger unavailable")):
            with self.assertRaises(RuntimeError):
                self.role()
        self.assertFalse(ApprovalRequest.objects.exists())
        self.assertEqual(self.role().status_code,302)
        row=ApprovalRequest.objects.get()
        with self.assertRaises(DatabaseError),transaction.atomic():
            ApprovalRequest.objects.filter(pk=row.pk).update(proposal={})
        with self.assertRaises(DatabaseError),transaction.atomic():
            ApprovalEvent.objects.filter(approval=row).update(reason="changed")
        with self.assertRaises(DatabaseError),transaction.atomic():
            ApprovalEvent.objects.filter(approval=row).delete()
        self.session(self.checker)
        with patch("config.approvals._event",side_effect=RuntimeError("ledger unavailable")):
            with self.assertRaises(RuntimeError):
                self.decide(row)
        row.refresh_from_db()
        self.assertEqual(row.status,"pending")
        self.assertFalse(Group.objects.filter(name="Portal: New role").exists())
        self.assertEqual(self.decide(row).status_code,302)
        with self.assertRaises(DatabaseError),transaction.atomic():
            ApprovalRequest.objects.filter(pk=row.pk).update(status="pending",decided=None,decided_by=None)
        self.assertTrue(audit.verify()[0])


from django.test import TransactionTestCase
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.db import connections


class ConcurrentApprovalTests(TransactionTestCase):
    def test_two_checker_requests_execute_once(self):
        U=get_user_model()
        maker=U.objects.create_superuser("parallel-maker")
        checker=U.objects.create_superuser("parallel-checker")
        row=approvals.submit(maker,checker,"role_permissions",{"name":"Portal: Parallel","permissions":[]},"Synthetic")
        barrier=Barrier(2)
        def worker():
            try:
                actor=U.objects.get(pk=checker.pk)
                barrier.wait(timeout=15)
                try:
                    approvals.decide(actor,row.pk,"approve","Synthetic")
                    return "executed"
                except approvals.Conflict:
                    return "conflict"
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:worker(),range(2)))
        self.assertCountEqual(results,["executed","conflict"])
        self.assertEqual(Group.objects.filter(name="Portal: Parallel").count(),1)
        self.assertEqual(ApprovalEvent.objects.filter(approval=row,action="executed").count(),1)
        self.assertTrue(audit.verify()[0])
