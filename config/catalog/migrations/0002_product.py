from django.db import migrations, models
import django.db.models.deletion
import django.core.validators
import uuid
from decimal import Decimal

class Migration(migrations.Migration):
    dependencies = [("catalog","0001_initial")]
    operations = [migrations.CreateModel(name="Product",fields=[
        ("id",models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
        ("photo",models.BinaryField(editable=False)),
        ("quantity",models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
        ("price",models.DecimalField(max_digits=12,decimal_places=2,validators=[django.core.validators.MinValueValidator(Decimal("0.01"))])),
        ("lead_days",models.PositiveIntegerField()),
        ("status",models.CharField(max_length=20,choices=[("draft","Draft"),("submitted","Submitted")],default="draft")),
        ("created",models.DateTimeField(auto_now_add=True)),
        ("vendor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="catalog.vendorprofile")),
        *[(kind,models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="+",to="catalog.master")) for kind in ("category","fabric","design","colour")],
    ])]
