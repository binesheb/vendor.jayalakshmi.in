from config import audit as activity_audit
from django import forms
from config.password_security import reset_password, remember_password, authorize_admin_reset
from config.catalog.models import AuditEvent, VendorProfile
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.db import transaction, IntegrityError
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

class AccountForm(forms.Form):
    username = forms.CharField(max_length=150)
    name = forms.CharField(max_length=150)
    role = forms.ChoiceField(choices=[("Vendor","Vendor"),("Purchase","Purchase team")])
    password = forms.CharField(widget=forms.PasswordInput, strip=False)
    business_name = forms.CharField(max_length=150,required=False)
    phone = forms.CharField(max_length=30,required=False)
    email = forms.EmailField(required=False)
    address = forms.CharField(widget=forms.Textarea,required=False)
    gstin = forms.CharField(max_length=15,required=False)
    mode = forms.ChoiceField(choices=VendorProfile._meta.get_field("mode").choices,initial="both",required=False)
    def clean_username(self):
        value = self.cleaned_data["username"].strip().lower()
        get_user_model()._meta.get_field("username").run_validators(value)
        if get_user_model().objects.filter(username__iexact=value).exists():
            raise forms.ValidationError("Username already exists.")
        return value
    def clean(self):
        data = super().clean()
        if data.get("role")=="Vendor":
            for field in ("business_name","phone"):
                if not data.get(field):
                    self.add_error(field,"Required for vendor accounts.")
            import re
            if data.get("gstin") and not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]",data["gstin"].upper()):
                self.add_error("gstin","Invalid GSTIN format.")
        if data.get("password"):
            validate_password(data["password"], get_user_model()(username=data.get("username",""), first_name=data.get("name","")))
        return data

@never_cache
@require_http_methods(["GET","POST"])
def accounts(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if not request.user.is_superuser:
        return HttpResponseForbidden("Administrator access required.")
    if request.method=="POST" and request.POST.get("operation") in ("profile","reset"):
        if request.POST["operation"]=="reset" and not authorize_admin_reset(request):
            return HttpResponseForbidden("Recent MFA sign-in, administrator password and identity verification required.")
        from config.catalog.views import ProfileForm
        with transaction.atomic():
            target=get_object_or_404(get_user_model().objects.select_for_update(),pk=request.POST.get("user_id"),is_superuser=False,is_staff=False)
            if request.POST["operation"]=="profile":
                if not target.groups.filter(name="Vendor").exists() or target.groups.filter(name="Purchase").exists():
                    return HttpResponseForbidden("Vendor access required.")
                profile=VendorProfile.objects.filter(user=target).first()
                data=request.POST.copy()
                data["user"]=str(target.pk)
                if target.is_active:
                    data["active"]="on"
                else:
                    data.pop("active",None)
                edit_form=ProfileForm(data,instance=profile)
                if edit_form.is_valid():
                    edit_form.save()
                    activity_audit.account(actor=request.user,target=target,action="vendor_profile_updated")
                    return redirect("manage_accounts")
            else:
                edit_form=ResetForm(request.POST)
                if edit_form.is_valid():
                    try:
                        reset_password(target, edit_form.cleaned_data["password"], actor=request.user)
                    except forms.ValidationError as exc:
                        edit_form.add_error("password",exc)
                    else:
                        target.groups.add(Group.objects.get_or_create(name="Password change required")[0])
                        activity_audit.account(actor=request.user,target=target,action="password_reset")
                        return redirect("manage_accounts")
            return render(request,"accounts/manage.html",{"form":AccountForm(),"accounts":get_user_model().objects.filter(is_superuser=False).select_related("vendorprofile").prefetch_related("groups"),"edit_errors":edit_form.errors},status=400)
    if request.method == "POST" and not request.is_secure():
        return HttpResponseForbidden("Account creation requires HTTPS.")
    form = AccountForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                data = form.cleaned_data
                user = get_user_model().objects.create_user(username=data["username"], first_name=data["name"], password=data["password"])
                user.groups.add(Group.objects.get_or_create(name=data["role"])[0], Group.objects.get_or_create(name="Password change required")[0])
                if data["role"]=="Purchase":
                    from config.catalog.models import OrganizationalScope
                    OrganizationalScope.objects.create(user=user,unrestricted=True)
                if data["role"]=="Vendor":
                    VendorProfile.objects.create(user=user,business_name=data["business_name"],contact_person=data["name"],phone=data["phone"],email=data["email"],address=data["address"],gstin=data["gstin"].upper(),mode=data["mode"] or "both",active=True)
                from config.catalog.notifications import notify_admin
                notify_admin("Account created: "+user.username)
                activity_audit.account(actor=request.user,target=user,action="account_created")
            return redirect("manage_accounts")
        except IntegrityError:
            form.add_error("username","Username already exists.")
    users = get_user_model().objects.filter(is_superuser=False).select_related("vendorprofile").prefetch_related("groups").order_by("username")
    return render(request,"accounts/manage.html",{"form":form,"accounts":users})

@never_cache
@require_POST
def toggle_account(request, user_id):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return HttpResponseForbidden("Administrator access required.")
    with transaction.atomic():
        user = get_object_or_404(get_user_model().objects.select_for_update(), pk=user_id, is_superuser=False, is_staff=False)
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        VendorProfile.objects.filter(user=user).update(active=user.is_active)
        if not user.is_active:
            # Invalidate existing sessions even if the account is later reactivated.
            remember_password(user)
            user.set_unusable_password()
            user.save(update_fields=["password"])
            from config.session_security import revoke_all
            revoke_all(request.user,user,reason="account_disabled")
        from config.catalog.notifications import notify_admin
        notify_admin(("Account enabled: " if user.is_active else "Account disabled: ")+user.username)
        activity_audit.account(actor=request.user,target=user,action="account_enabled" if user.is_active else "account_disabled")
    return redirect("manage_accounts")

class ResetForm(forms.Form):
    password = forms.CharField(widget=forms.PasswordInput, strip=False)

@never_cache
@require_http_methods(["GET","POST"])
def reset_account(request, user_id):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return HttpResponseForbidden("Administrator access required.")
    user = get_object_or_404(get_user_model(), pk=user_id, is_superuser=False, is_staff=False)
    form = ResetForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        if not authorize_admin_reset(request):
            return HttpResponseForbidden("Recent MFA sign-in, administrator password and identity verification required.")
        with transaction.atomic():
            user = get_object_or_404(get_user_model().objects.select_for_update(), pk=user_id, is_superuser=False, is_staff=False)
            try:
                reset_password(user, form.cleaned_data["password"], actor=request.user)
            except forms.ValidationError as exc:
                form.add_error("password", exc)
            else:
                user.groups.add(Group.objects.get_or_create(name="Password change required")[0])
                from config.catalog.notifications import notify_admin
                notify_admin("Password reset: "+user.username)
                activity_audit.account(actor=request.user,target=user,action="password_reset")
                return redirect("manage_accounts")
    return render(request,"accounts/reset.html",{"form":form,"target":user})
