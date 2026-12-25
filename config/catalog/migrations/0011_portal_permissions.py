from django.db import migrations
CAPS=("review_read","review_decide","allocation_read","allocation_write","reports_read","audit_read","masters_manage")
def seed(apps,schema_editor):
    alias=schema_editor.connection.alias
    CT=apps.get_model("contenttypes","ContentType")
    Permission=apps.get_model("auth","Permission")
    Group=apps.get_model("auth","Group")
    ct,_=CT.objects.using(alias).get_or_create(app_label="catalog",model="product")
    permissions={}
    for cap in CAPS:
        permissions[cap],_=Permission.objects.using(alias).get_or_create(content_type=ct,codename="portal_"+cap,defaults={"name":"Portal "+cap})
    purchase,_=Group.objects.using(alias).get_or_create(name="Purchase")
    purchase.permissions.add(*(permissions[c] for c in CAPS[:5]))
class Migration(migrations.Migration):
    dependencies=[("catalog","0010_standard_masters"),("auth","0012_alter_user_first_name_max_length")]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
