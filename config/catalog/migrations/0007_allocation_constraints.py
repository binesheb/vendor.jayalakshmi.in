from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[("catalog","0006_notification")]
    operations=[
        migrations.AddConstraint(model_name="allocation",constraint=models.UniqueConstraint(fields=["product"],condition=models.Q(confirmed=True),name="one_confirmed_allocation")),
        migrations.AddConstraint(model_name="allocation",constraint=models.CheckConstraint(condition=models.Q(confirmed=False)|models.Q(total__gt=0),name="confirmed_allocation_positive")),
        migrations.AddConstraint(model_name="allocation",constraint=models.CheckConstraint(condition=models.Q(value__gte=0),name="allocation_value_nonnegative")),
    ]
