from importlib import import_module
from django.apps import apps
from django.db import connection
from django.test import TestCase
from config.catalog.models import Master

class StandardMasterTests(TestCase):
    def test_seed_preserves_existing_records(self):
        migration=import_module("config.catalog.migrations.0010_standard_masters")
        cotton=Master.objects.get(kind="fabric",name="Cotton")
        cotton.active=False
        cotton.description="Custom description"
        cotton.save()
        count=Master.objects.count()
        with connection.schema_editor(atomic=False) as editor:
            migration.seed(apps,editor)
            migration.seed(apps,editor)
        cotton.refresh_from_db()
        self.assertFalse(cotton.active)
        self.assertEqual(cotton.description,"Custom description")
        self.assertEqual(Master.objects.count(),count)
        for kind,total in (("fabric",40),("design",50),("colour",96)):
            self.assertEqual(Master.objects.filter(kind=kind).count(),total)
