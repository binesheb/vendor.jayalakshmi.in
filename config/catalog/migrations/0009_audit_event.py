from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("catalog","0008_login_throttle"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="AuditEvent",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("action",models.CharField(max_length=40)),
            ("created",models.DateTimeField(auto_now_add=True)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to=settings.AUTH_USER_MODEL)),
            ("target",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.RunSQL(
            """CREATE FUNCTION catalog_audit_guard() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Audit events are append-only'; END; $$;
            CREATE TRIGGER catalog_audit_immutable BEFORE UPDATE OR DELETE ON catalog_auditevent FOR EACH ROW EXECUTE FUNCTION catalog_audit_guard();""",
            """DROP TRIGGER catalog_audit_immutable ON catalog_auditevent; DROP FUNCTION catalog_audit_guard();"""
        ),
    ]
