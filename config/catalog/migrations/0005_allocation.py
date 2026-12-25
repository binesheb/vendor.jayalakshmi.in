from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
class Migration(migrations.Migration):
    dependencies=[("catalog","0004_alternative"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[migrations.CreateModel(name="Allocation",fields=[
        ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
        ("mode",models.CharField(max_length=20,choices=[("central","Centralised"),("direct","Direct showroom")])),
        ("quantities",models.JSONField(default=dict)),("total",models.PositiveIntegerField()),
        ("value",models.DecimalField(max_digits=24,decimal_places=2)),("confirmed",models.BooleanField(default=False)),
        ("created",models.DateTimeField(auto_now_add=True)),
        ("product",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="catalog.product")),
        ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
    ])]
