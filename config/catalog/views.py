import re
from django import forms
from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from .models import Master, VendorProfile
from config.rbac import permitted
from config import audit as activity_audit

class MasterForm(forms.ModelForm):
    class Meta:
        model = Master
        fields = ["kind","name","code","description","active"]
    def clean(self):
        data = super().clean()
        kind, code = data.get("kind"), data.get("code","")
        if kind == "showroom" and not re.fullmatch(r"[A-Za-z0-9-]{1,30}",code):
            self.add_error("code","Enter a showroom shortcode.")
        if kind == "colour" and code and not re.fullmatch(r"#[0-9A-Fa-f]{6}",code):
            self.add_error("code","Use a six-digit hex colour, e.g. #681D32.")
        if self.instance.pk and kind != self.instance.kind:
            self.add_error("kind","Existing record types cannot be changed.")
        return data

class ProfileForm(forms.ModelForm):
    class Meta:
        model = VendorProfile
        fields = ["user","business_name","contact_person","phone","email","address","gstin","mode","active"]
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["user"].queryset = get_user_model().objects.filter(groups__name="Vendor",is_superuser=False,is_staff=False).exclude(groups__name="Purchase").distinct()
        if self.instance.pk:
            self.fields["user"].disabled = True
    def clean_gstin(self):
        value = self.cleaned_data["gstin"].upper()
        if value and not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]",value):
            raise forms.ValidationError("Invalid GSTIN format.")
        return value

@never_cache
@require_http_methods(["GET","POST"])
def manage(request, section="master", pk=None):
    if not permitted(request.user,"masters_manage"):
        return HttpResponseForbidden("Administrator access required.")
    if section == "vendors":
        return redirect("manage_accounts")
    if section != "master":
        from django.http import Http404
        raise Http404()
    model, form_class = Master,MasterForm
    instance = get_object_or_404(model,pk=pk) if pk else None
    form = form_class(request.POST if request.method=="POST" else None,instance=instance)
    if request.method=="POST" and form.is_valid():
        try:
            with transaction.atomic():
                item = form.save()
                activity_audit.master(request.user,item,pk is None)
            return redirect("catalog_manage",section=section)
        except IntegrityError:
            form.add_error(None,"A matching record already exists.")
    records = model.objects.all()
    return render(request,"accounts/catalog.html",{"form":form,"records":records,"section":section,"editing":instance})
