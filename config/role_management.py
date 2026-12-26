from config import audit as activity_audit
from django import forms
from django.contrib.auth.models import Group, Permission
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import render,redirect,get_object_or_404
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from config.rbac import CAPABILITIES
from config.catalog.models import AuditEvent
class RoleForm(forms.Form):
    name=forms.CharField(max_length=142)
    permissions=forms.ModelMultipleChoiceField(queryset=Permission.objects.none(),required=False,widget=forms.CheckboxSelectMultiple)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["permissions"].queryset=Permission.objects.filter(content_type__app_label="catalog",content_type__model="product",codename__in=["portal_"+c for c in CAPABILITIES])
    def clean_name(self):
        name=self.cleaned_data["name"].strip()
        if name.casefold() in ("vendor","purchase","password change required"):
            raise forms.ValidationError("Reserved role.")
        return name
@never_cache
@require_http_methods(["GET","POST"])
def roles(request):
    if not request.user.is_authenticated or not request.user.is_active or not request.user.is_superuser:
        return HttpResponseForbidden()
    form=RoleForm(request.POST if request.method=="POST" else None)
    if request.method=="POST":
        with transaction.atomic():
            if request.POST.get("operation")=="assign":
                target=get_object_or_404(get_user_model().objects.select_for_update(),pk=request.POST.get("user"),is_superuser=False,is_staff=False)
                group=get_object_or_404(Group,pk=request.POST.get("role"),name__startswith="Portal: ")
                if target.groups.filter(name="Vendor").exists():
                    return HttpResponseForbidden()
                if request.POST.get("action")=="grant":
                    target.groups.add(group)
                elif request.POST.get("action")=="revoke":
                    target.groups.remove(group)
                else:
                    return HttpResponseForbidden()
                activity_audit.account(actor=request.user,target=target,action="role_assignment_changed")
                return redirect("manage_roles")
            if form.is_valid():
                group,_=Group.objects.get_or_create(name="Portal: "+form.cleaned_data["name"])
                group.permissions.set(form.cleaned_data["permissions"])
                activity_audit.account(actor=request.user,target=request.user,action="role_permissions_changed")
                return redirect("manage_roles")
    return render(request,"accounts/roles.html",{"form":form,"roles":Group.objects.filter(name__startswith="Portal: ").prefetch_related("permissions"),"users":get_user_model().objects.filter(is_superuser=False,is_staff=False).exclude(groups__name="Vendor")})
