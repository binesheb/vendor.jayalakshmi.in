from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

class Master(models.Model):
    KINDS = [(x,x.title()) for x in ("category","fabric","design","colour","showroom")]
    kind = models.CharField(max_length=20, choices=KINDS)
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30, blank=True)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(Lower("name"), "kind", name="catalog_unique_name_kind"), models.UniqueConstraint(Lower("code"), "kind", condition=~models.Q(code=""), name="catalog_unique_code_kind")]
        ordering = ["kind","name"]
    def __str__(self):
        return self.name

class VendorProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    business_name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=150)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    address = models.TextField()
    gstin = models.CharField(max_length=15, blank=True)
    mode = models.CharField(max_length=20, choices=[("central","Centralised"),("direct","Direct showroom"),("both","Both")], default="both")
    active = models.BooleanField(default=True)
