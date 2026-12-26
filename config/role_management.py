from django import forms
from django.contrib.auth.models import Group, Permission
from django.contrib.auth import get_user_model
from django.http import HttpResponseForbidden
from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from config.rbac import CAPABILITIES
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
    from config.approvals import administrator
    from config.approval_views import MakerForm, request_change
    if not request.is_secure() or not administrator(request.user):
        return HttpResponseForbidden()
    form=RoleForm(request.POST if request.method=="POST" and request.POST.get("operation")!="assign" else None)
    if request.method=="POST":
        if request.POST.get("operation")=="assign":
            class AssignmentForm(forms.Form):
                user=forms.IntegerField(min_value=1,max_value=2**63-1)
                role=forms.IntegerField(min_value=1,max_value=2**63-1)
                action=forms.ChoiceField(choices=[("grant","Grant"),("revoke","Revoke")])
            assignment=AssignmentForm(request.POST)
            if not assignment.is_valid():
                from django.http import HttpResponseBadRequest
                return HttpResponseBadRequest("Invalid assignment.")
            data=assignment.cleaned_data
            return request_change(request,"role_assignment",{"user_id":data["user"],"group_id":data["role"],"action":data["action"]})
        if form.is_valid():
            return request_change(request,"role_permissions",{"name":"Portal: "+form.cleaned_data["name"],
                "permissions":sorted(form.cleaned_data["permissions"].values_list("codename",flat=True))})
    return render(request,"accounts/roles.html",{"form":form,"maker":MakerForm(request.user),"assignment_maker":MakerForm(request.user,auto_id="assignment_%s"),"roles":Group.objects.filter(name__startswith="Portal: ").prefetch_related("permissions"),"users":get_user_model().objects.filter(is_superuser=False,is_staff=False).exclude(groups__name="Vendor")},status=400 if request.method=="POST" else 200)
