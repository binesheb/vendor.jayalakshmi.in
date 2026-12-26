from config.test_mfa import force_mfa_login
from django.contrib.auth import get_user_model
from django.db import DatabaseError, transaction
from django.test import TestCase
from django.urls import reverse
from config.catalog.models import AuditEvent

class AuditTests(TestCase):
    def test_account_toggle_records_actor_and_target(self):
        admin=get_user_model().objects.create_superuser(username="audit-admin")
        target=get_user_model().objects.create_user(username="audit-target")
        force_mfa_login(self.client, admin)
        self.assertEqual(self.client.post(reverse("toggle_account",args=[target.pk]),secure=True).status_code,302)
        event=AuditEvent.objects.get(actor=admin,target=target)
        self.assertEqual(event.action,"account_disabled")
        self.assertContains(self.client.get(reverse("admin_activity"),secure=True),"audit-target")
        with self.assertRaises(DatabaseError), transaction.atomic():
            AuditEvent.objects.filter(pk=event.pk).update(action="changed")
        with self.assertRaises(DatabaseError), transaction.atomic():
            AuditEvent.objects.filter(pk=event.pk).delete()
        event.refresh_from_db()
        self.assertEqual(event.action,"account_disabled")
