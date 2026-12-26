"""Synthetic incident simulations: no real incident or external notification."""
from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import DatabaseError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from config import audit
from config.catalog.models import SecurityIncident, IncidentEvent, AuditLedger, OrganizationalScope
from config.test_mfa import force_mfa_login


class IncidentTests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.admin=U.objects.create_superuser("incident-admin")
        self.officer=U.objects.create_user("incident-officer")
        self.other=U.objects.create_user("incident-other")
        self.reader=U.objects.create_user("incident-reader")
        self.role=Group.objects.create(name="Portal: Incident officers")
        self.readrole=Group.objects.create(name="Portal: Incident readers")
        self.readperm=Permission.objects.get(content_type__app_label="catalog",codename="portal_incidents_read")
        self.manageperm=Permission.objects.get(content_type__app_label="catalog",codename="portal_incidents_manage")
        self.role.permissions.add(self.readperm,self.manageperm)
        self.readrole.permissions.add(self.readperm)
        for user in (self.officer,self.other,self.reader):
            OrganizationalScope.objects.create(user=user,unrestricted=True)
        self.officer.groups.add(self.role)
        self.other.groups.add(self.role)
        self.reader.groups.add(self.readrole)
        self.url=reverse("incident_register")
        force_mfa_login(self.client,self.admin)

    def create(self, **changes):
        payload={"title":"Synthetic incident title","summary":"Synthetic restricted narrative","severity":"high","assignee":self.officer.pk}
        payload.update(changes)
        return self.client.post(self.url,payload,secure=True)

    def case(self):
        self.assertEqual(self.create().status_code,302)
        return SecurityIncident.objects.get()

    def action(self,row,op,**changes):
        row.refresh_from_db()
        payload={"operation":op,"version":row.version,"note":"Synthetic restricted note"}
        payload.update(changes)
        return self.client.post(reverse("incident_detail",args=[row.pk]),payload,secure=True)

    @override_settings(PORTAL_INCIDENT_RESPONSE_MINUTES={"critical":5,"high":20,"medium":60,"low":120})
    def test_create_deadline_and_severity(self):
        row=self.case()
        self.assertAlmostEqual((row.response_due-row.created).total_seconds(),1200,delta=2)
        self.assertEqual(row.state,"reported")
        self.assertEqual(row.assignee,self.officer)
        self.assertEqual(self.action(row,"severity",severity="critical").status_code,302)
        row.refresh_from_db()
        target=row.response_due
        self.assertAlmostEqual((target-row.created).total_seconds(),300,delta=2)
        self.assertEqual(self.action(row,"severity",severity="low").status_code,302)
        row.refresh_from_db()
        self.assertEqual(row.response_due,target)
        with patch("django.utils.timezone.now",return_value=target+timedelta(seconds=1)):
            self.assertTrue(row.response_late)
        self.assertNotIn("Synthetic restricted narrative",str(list(AuditLedger.objects.values_list("payload",flat=True))))
        self.assertTrue(audit.verify()[0])

    def test_assignment_escalation_and_lifecycle(self):
        row=self.case()
        self.assertEqual(self.action(row,"transition",state="closed").status_code,400)
        self.client.force_login(self.other)
        self.assertEqual(self.action(row,"transition",state="investigating").status_code,403)
        self.assertEqual(self.action(row,"escalate",assignee=self.other.pk).status_code,302)
        row.refresh_from_db()
        self.assertEqual(row.assignee,self.other)
        self.assertEqual(row.escalation_count,1)
        for state in ("investigating","contained","recovered","closed","investigating"):
            self.assertEqual(self.action(row,"transition",state=state).status_code,302)
        row.refresh_from_db()
        self.assertIsNotNone(row.acknowledged)
        self.assertEqual(row.state,"investigating")
        self.assertEqual(row.events.filter(kind="transition").count(),5)
        self.assertTrue(audit.verify()[0])

    def test_ineligible_assignee_and_stale_write(self):
        self.assertEqual(self.create(assignee=self.reader.pk).status_code,400)
        row=self.case()
        original=row.version
        self.assertEqual(self.action(row,"assign",assignee=self.reader.pk).status_code,400)
        self.assertEqual(self.action(row,"assign",assignee=self.other.pk).status_code,302)
        self.assertEqual(self.action(row,"assign",assignee=self.officer.pk,version=original).status_code,409)
        row.refresh_from_db()
        self.assertEqual(row.assignee,self.other)

    def test_evidence_custody_is_case_bound_and_restricted(self):
        row=self.case()
        self.assertEqual(self.action(row,"evidence",reference="restricted-store/test",custodian="Officer",digest="bad").status_code,400)
        self.assertEqual(self.action(row,"evidence",reference="restricted-store/test",custodian="Officer",digest="a"*64).status_code,302)
        evidence=row.events.get(kind="evidence")
        self.assertEqual(self.action(row,"custody",evidence=evidence.pk,custodian="Next officer").status_code,302)
        self.assertEqual(row.events.get(kind="custody").details["evidence_id"],str(evidence.pk))
        self.assertEqual(self.create(title="Another case").status_code,302)
        other=SecurityIncident.objects.exclude(pk=row.pk).get()
        self.assertEqual(self.action(other,"custody",evidence=evidence.pk,custodian="Wrong").status_code,400)
        self.assertNotIn("restricted-store/test",str(list(AuditLedger.objects.values_list("payload",flat=True))))
        self.assertNotIn("a"*64,str(list(AuditLedger.objects.values_list("payload",flat=True))))
        self.assertContains(self.client.get(reverse("incident_detail",args=[row.pk]),secure=True),"restricted-store/test")

    def test_reviewed_external_deadline_and_completion(self):
        row=self.case()
        due=timezone.localtime(timezone.now()-timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
        self.assertEqual(self.action(row,"deadline",basis="Synthetic reviewed basis",due=due).status_code,302)
        event=row.events.get(kind="deadline")
        self.assertContains(self.client.get(reverse("incident_detail",args=[row.pk]),secure=True),"Overdue")
        self.assertEqual(self.action(row,"deadline_complete",deadline=event.pk).status_code,302)
        self.assertEqual(self.action(row,"deadline_complete",deadline=event.pk).status_code,400)
        self.assertContains(self.client.get(reverse("incident_detail",args=[row.pk]),secure=True),"Completed")
        self.assertTrue(audit.verify()[0])

    def test_permissions_csrf_transport(self):
        row=self.case()
        detail=reverse("incident_detail",args=[row.pk])
        self.client.force_login(self.reader)
        self.assertContains(self.client.get(detail,secure=True),row.title)
        self.assertEqual(self.action(row,"escalate",assignee=self.other.pk).status_code,403)
        self.assertEqual(self.create().status_code,403)
        self.reader.groups.add(Group.objects.get_or_create(name="Vendor")[0])
        self.assertEqual(self.client.get(detail,secure=True).status_code,403)
        self.reader.groups.remove(Group.objects.get(name="Vendor"))
        self.reader.organizationalscope.unrestricted=False
        self.reader.organizationalscope.save()
        self.assertEqual(self.client.get(detail,secure=True).status_code,403)
        self.assertEqual(Client().get(detail,secure=True).status_code,403)
        force_mfa_login(self.client,self.admin)
        self.assertEqual(self.client.get(detail).status_code,403)
        c=Client(enforce_csrf_checks=True)
        force_mfa_login(c,self.admin)
        self.assertEqual(c.post(self.url,{},secure=True).status_code,403)

    def test_audit_failure_rolls_back_and_history_immutable(self):
        with patch("config.catalog.incidents.audit.append",side_effect=RuntimeError("audit unavailable")):
            with self.assertRaises(RuntimeError):
                self.create()
        self.assertFalse(SecurityIncident.objects.exists())
        row=self.case()
        with patch("config.catalog.incidents.audit.append",side_effect=RuntimeError("audit unavailable")):
            with self.assertRaises(RuntimeError):
                self.action(row,"escalate",assignee=self.other.pk)
        row.refresh_from_db()
        self.assertEqual(row.escalation_count,0)
        self.assertEqual(row.events.count(),1)
        for action in ("update","delete"):
            with self.assertRaises(DatabaseError),transaction.atomic():
                queryset=IncidentEvent.objects.filter(incident=row)
                queryset.update(note="changed") if action=="update" else queryset.delete()
        self.assertTrue(audit.verify()[0])

    def test_permission_revoked_after_assignment(self):
        row=self.case()
        self.officer.groups.remove(self.role)
        self.client.force_login(self.officer)
        self.assertEqual(self.client.get(reverse("incident_detail",args=[row.pk]),secure=True).status_code,403)
        force_mfa_login(self.client,self.admin)
        self.assertEqual(self.action(row,"escalate",assignee=self.other.pk).status_code,302)
