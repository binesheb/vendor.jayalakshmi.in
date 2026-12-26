"""Explicit application capabilities; vendor boundary is never grantable."""
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
CAPABILITIES = ("review_read","review_decide","allocation_read","allocation_write","reports_read","audit_read","masters_manage","documents_read","incidents_read","incidents_manage")
def permitted(user, capability):
    if capability not in CAPABILITIES or not user.is_authenticated or not user.is_active:
        return False
    if user.is_superuser:
        return True
    if user.groups.filter(name="Vendor").exists():
        return False
    from config.org_scope import global_access
    return global_access(user) and user.has_perm("catalog.portal_"+capability)
def internal(user):
    return any(permitted(user,c) for c in CAPABILITIES)
