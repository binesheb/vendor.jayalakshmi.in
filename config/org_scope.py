from config.catalog.models import OrganizationalScope
def global_access(user):
    if not user.is_authenticated or not user.is_active:
        return False
    if user.is_superuser:
        return True
    if user.groups.filter(name="Vendor").exists():
        return False
    scope=OrganizationalScope.objects.filter(user=user).first()
    return bool(scope and scope.unrestricted)
def showroom_ids(user):
    if not user.is_authenticated or not user.is_active or user.groups.filter(name="Vendor").exists():
        return []
    scope=OrganizationalScope.objects.filter(user=user).first()
    if not scope:
        return []
    return list(scope.showrooms.filter(kind="showroom",active=True).values_list("pk",flat=True))
