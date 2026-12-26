from config import audit as activity_audit
from django import forms
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import render,redirect,get_object_or_404
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from config.catalog.models import OrganizationalScope, Department, Master, AuditEvent
class ScopeForm(forms.Form):
    user=forms.ModelChoiceField(queryset=get_user_model().objects.none())
    unrestricted=forms.BooleanField(required=False)
    showrooms=forms.ModelMultipleChoiceField(queryset=Master.objects.filter(kind="showroom",active=True),required=False)
    departments=forms.ModelMultipleChoiceField(queryset=Department.objects.filter(active=True),required=False)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["user"].queryset=get_user_model().objects.filter(is_superuser=False,is_staff=False).exclude(groups__name="Vendor")
class DepartmentForm(forms.ModelForm):
    class Meta:
        model=Department
        fields=["name","active"]
@never_cache
@require_http_methods(["GET","POST"])
def scopes(request):
    if not request.user.is_authenticated or not request.user.is_active or not request.user.is_superuser:
        return HttpResponseForbidden()
    department=request.POST.get("operation")=="department"
    form=ScopeForm(request.POST if request.method=="POST" and not department else None)
    dept=DepartmentForm(request.POST if request.method=="POST" and department else None)
    if request.method=="POST":
        with transaction.atomic():
            if department and dept.is_valid():
                dept.save()
                activity_audit.account(actor=request.user,target=request.user,action="department_created")
                return redirect("manage_scopes")
            if not department and form.is_valid():
                data=form.cleaned_data
                user=get_object_or_404(get_user_model().objects.select_for_update(),pk=data["user"].pk,is_superuser=False,is_staff=False)
                if user.groups.filter(name="Vendor").exists():
                    return HttpResponseForbidden()
                scope,_=OrganizationalScope.objects.update_or_create(user=user,defaults={"unrestricted":data["unrestricted"]})
                scope.showrooms.set(data["showrooms"])
                scope.departments.set(data["departments"])
                activity_audit.account(actor=request.user,target=user,action="organizational_scope_changed")
                return redirect("manage_scopes")
    return render(request,"accounts/scopes.html",{"form":form,"dept":dept,"scopes":OrganizationalScope.objects.select_related("user").prefetch_related("showrooms","departments")})
