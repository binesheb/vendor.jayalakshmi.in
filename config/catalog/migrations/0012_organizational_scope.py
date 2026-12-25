from django.db import migrations, models
from django.conf import settings
import django.db.models.deletion
def preserve(apps,editor):
    User=apps.get_model("auth","User")
    Scope=apps.get_model("catalog","OrganizationalScope")
    alias=editor.connection.alias
    for pk in User.objects.using(alias).filter(groups__name="Purchase").exclude(groups__name="Vendor").distinct().values_list("pk",flat=True):
        Scope.objects.using(alias).get_or_create(user_id=pk,defaults={"unrestricted":True})
class Migration(migrations.Migration):
    dependencies=[("catalog","0011_portal_permissions"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="Department",fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("name",models.CharField(max_length=150,unique=True)),("active",models.BooleanField(default=True))]),
        migrations.CreateModel(name="OrganizationalScope",fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("unrestricted",models.BooleanField(default=False)),("user",models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,to=settings.AUTH_USER_MODEL)),("showrooms",models.ManyToManyField(blank=True,to="catalog.master")),("departments",models.ManyToManyField(blank=True,to="catalog.department"))]),
        migrations.RunPython(preserve,migrations.RunPython.noop)]
