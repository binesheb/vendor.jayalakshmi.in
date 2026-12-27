"""Conservatively reconcile disabled or incomplete legacy vendor identities."""
from django.conf import settings
from django.db import migrations
from django.contrib.auth.hashers import make_password, is_password_usable
from django.utils import timezone


def reconcile(apps, schema_editor):
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    Profile = apps.get_model("catalog", "VendorProfile")
    History = apps.get_model("catalog", "PasswordHistory")
    Control = apps.get_model("catalog", "SessionControl")
    Session = apps.get_model("catalog", "PortalSession")
    db = schema_editor.connection.alias
    users = User.objects.using(db).filter(groups__name="Vendor",is_staff=False,is_superuser=False).exclude(groups__name="Purchase")
    for user in users.iterator():
        profile = Profile.objects.using(db).filter(user_id=user.pk).first()
        if profile is not None and profile.active == user.is_active:
            continue
        if user.is_active and is_password_usable(user.password) and user.password:
            History.objects.using(db).create(user_id=user.pk,encoded=user.password)
            user.password = make_password(None)
        user.is_active = False
        user.save(using=db,update_fields=["is_active","password"])
        Profile.objects.using(db).filter(user_id=user.pk).update(active=False)
        Control.objects.using(db).update_or_create(user_id=user.pk,defaults={"reject_legacy":True})
        Session.objects.using(db).filter(user_id=user.pk,revoked__isnull=True).update(revoked=timezone.now(),ended_reason="legacy_vendor_suspended")


class Migration(migrations.Migration):
    dependencies = [("catalog","0021_active_sessions")]
    operations = [migrations.RunPython(reconcile)]
