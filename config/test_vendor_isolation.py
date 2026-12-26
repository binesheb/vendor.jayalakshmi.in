from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse
from config.catalog.models import VendorProfile, Master, Product, Notification
from config.vendor_access import owned_products, visible_notifications
class VendorIsolationTests(TestCase):
    def setUp(self):
        group,_=Group.objects.get_or_create(name="Vendor")
        self.profiles=[]
        for name in ("isolation-a","isolation-b"):
            user=get_user_model().objects.create_user(name)
            user.groups.add(group)
            self.profiles.append(VendorProfile.objects.create(user=user,business_name=name,contact_person=name,phone="123",address="Test"))
        masters={k:Master.objects.filter(kind=k).first() or Master.objects.create(kind=k,name="Isolation test") for k in ("category","fabric","design","colour")}
        self.products=[Product.objects.create(vendor=p,photo=b"test",quantity=1,price=10,lead_days=1,**masters) for p in self.profiles]
        self.client.force_login(self.profiles[0].user)
    def test_cross_vendor_urls(self):
        other=self.products[1]
        for name,kwargs in (("product_photo",{"pk":other.pk}),("product_edit",{"pk":other.pk}),("product_alternative",{"original":other.pk})):
            self.assertEqual(self.client.get(reverse(name,kwargs=kwargs)).status_code,404)
            if name!="product_photo":
                self.assertEqual(self.client.post(reverse(name,kwargs=kwargs),{}).status_code,404)
        self.assertEqual(self.client.get(reverse("product_photo",kwargs={"pk":self.products[0].pk})).status_code,200)
    def test_owned_draft_and_alternative_edit_load(self):
        own = self.products[0]
        own.status = "draft"
        own.save(update_fields=["status"])
        self.assertEqual(self.client.get(reverse("product_edit", kwargs={"pk": own.pk})).status_code, 200)
        own.status = "alternative"
        own.save(update_fields=["status"])
        self.assertEqual(self.client.get(reverse("product_alternative", kwargs={"original": own.pk})).status_code, 200)

    def test_corrupt_cross_vendor_parent(self):
        Product.objects.filter(pk=self.products[0].pk).update(alternative_to=self.products[1])
        self.assertFalse(owned_products(self.profiles[0]).exists())
    def test_misdirected_notification(self):
        user=self.profiles[0].user
        record=Notification.objects.create(recipient=user,product=self.products[1],message="Private")
        self.assertFalse(visible_notifications(user).filter(pk=record.pk).exists())
        self.client.post(reverse("notifications_read"))
        record.refresh_from_db()
        self.assertFalse(record.read)
    def test_inactive_profile(self):
        self.profiles[0].active=False
        self.profiles[0].save()
        self.assertEqual(self.client.get(reverse("product_history")).status_code,403)
