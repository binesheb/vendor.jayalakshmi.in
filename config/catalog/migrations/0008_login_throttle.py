from django.db import migrations, models
class Migration(migrations.Migration):
    dependencies=[("catalog","0007_allocation_constraints")]
    operations=[migrations.CreateModel(name="LoginThrottle",fields=[
        ("key",models.CharField(max_length=64,primary_key=True,serialize=False)),
        ("count",models.PositiveIntegerField(default=0)),
        ("expires",models.DateTimeField(db_index=True)),
    ])]
