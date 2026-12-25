from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
from django.db.models.functions import Lower

class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Master", fields=[
            ("id",models.BigAutoField(primary_key=True,serialize=False,auto_created=True,verbose_name="ID")),
            ("kind",models.CharField(max_length=20,choices=[(x,x.title()) for x in ("category","fabric","design","colour","showroom")])),
            ("name",models.CharField(max_length=150)),("code",models.CharField(max_length=30,blank=True)),
            ("description",models.TextField(blank=True)),("active",models.BooleanField(default=True)),
        ], options={"ordering":["kind","name"]}),
        migrations.AddConstraint(model_name="master",constraint=models.UniqueConstraint(Lower("name"),"kind",name="catalog_unique_name_kind")),
        migrations.AddConstraint(model_name="master",constraint=models.UniqueConstraint(Lower("code"),"kind",condition=~models.Q(code=""),name="catalog_unique_code_kind")),
        migrations.CreateModel(name="VendorProfile",fields=[
            ("id",models.BigAutoField(primary_key=True,serialize=False,auto_created=True,verbose_name="ID")),
            ("business_name",models.CharField(max_length=150)),("contact_person",models.CharField(max_length=150)),
            ("phone",models.CharField(max_length=30)),("email",models.EmailField(max_length=254,blank=True)),
            ("address",models.TextField()),("gstin",models.CharField(max_length=15,blank=True)),
            ("mode",models.CharField(max_length=20,choices=[("central","Centralised"),("direct","Direct showroom"),("both","Both")],default="both")),
            ("active",models.BooleanField(default=True)),
            ("user",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ]),
    ]
