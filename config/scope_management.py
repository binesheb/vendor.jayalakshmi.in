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
    from config.approvals import administrator
    from config.approval_views import MakerForm, request_change
    if not request.is_secure() or not administrator(request.user):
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
                return request_change(request,"scope",{"user_id":data["user"].pk,"unrestricted":data["unrestricted"],
                    "showrooms":list(data["showrooms"].order_by("pk").values("id","name")),
                    "departments":list(data["departments"].order_by("pk").values("id","name"))})
    return render(request,"accounts/scopes.html",{"form":form,"dept":dept,"maker":MakerForm(request.user),"scopes":OrganizationalScope.objects.select_related("user").prefetch_related("showrooms","departments")})
