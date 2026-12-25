from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("catalog","0003_decision")]
    operations = [migrations.AddField(model_name="product",name="alternative_to",field=models.ForeignKey(null=True,blank=True,on_delete=django.db.models.deletion.PROTECT,related_name="alternatives",to="catalog.product"))]
