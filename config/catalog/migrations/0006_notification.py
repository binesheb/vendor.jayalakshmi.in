from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("catalog","0005_allocation"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[migrations.CreateModel(name="Notification",fields=[
        ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
        ("message",models.CharField(max_length=300)),("read",models.BooleanField(default=False)),("created",models.DateTimeField(auto_now_add=True)),
        ("recipient",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to=settings.AUTH_USER_MODEL)),
        ("product",models.ForeignKey(null=True,blank=True,on_delete=django.db.models.deletion.PROTECT,to="catalog.product")),
    ])]
