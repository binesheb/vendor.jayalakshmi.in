from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("catalog","0002_product"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.AlterField(model_name="product",name="status",field=models.CharField(max_length=20,default="draft",choices=[("draft","Draft"),("submitted","Submitted"),("approved","Approved"),("rejected","Rejected"),("hold","On hold"),("alternative","Alternative requested")])),
        migrations.CreateModel(name="Decision",fields=[
            ("id",models.BigAutoField(primary_key=True,serialize=False,auto_created=True,verbose_name="ID")),
            ("previous",models.CharField(max_length=20)),
            ("decision",models.CharField(max_length=20,choices=[("approved","Approve"),("rejected","Reject"),("hold","Hold"),("alternative","Request alternative")])),
            ("remarks",models.TextField(max_length=2000)),
            ("created",models.DateTimeField(auto_now_add=True)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("product",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="catalog.product")),
        ]),
    ]
