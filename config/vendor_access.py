from django.db.models import Q
from config.catalog.models import VendorProfile, Product, Notification

def active_vendor(user):
    if not user.is_authenticated or not user.is_active or user.is_superuser or user.is_staff:
        return None
    if not user.groups.filter(name="Vendor").exists() or user.groups.filter(name="Purchase").exists():
        return None
    return VendorProfile.objects.filter(user=user,active=True).first()

def vendor_login_allowed(user):
    # Administrative roles retain their independent authentication policy.
    if user.is_superuser or user.is_staff or not user.groups.filter(name="Vendor").exists():
        return True
    return active_vendor(user) is not None

def owned_products(profile):
    if profile is None:
        return Product.objects.none()
    return Product.objects.filter(vendor=profile).filter(Q(alternative_to__isnull=True)|Q(alternative_to__vendor=profile))

def visible_notifications(user):
    if not user.is_authenticated or not user.is_active:
        return Notification.objects.none()
    records=Notification.objects.filter(recipient=user)
    if user.groups.filter(name="Vendor").exists() and not user.is_superuser:
        profile=active_vendor(user)
        if profile is None:
            return records.none()
        return records.filter(Q(product__isnull=True)|Q(product__in=owned_products(profile)))
    from config.rbac import permitted
    if not permitted(user,"review_read"):
        return records.filter(product__isnull=True)
    return records.exclude(product__status="draft")
