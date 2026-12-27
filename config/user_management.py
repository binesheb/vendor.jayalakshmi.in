from config import audit as activity_audit
from django import forms
from config.password_security import reset_password, remember_password, authorize_admin_reset
from config.catalog.models import VendorProfile
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.db import transaction, IntegrityError
from django.http import HttpResponseForbidden, HttpResponseBadRequest, HttpResponse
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
    address = forms.CharField(widget=forms.Textarea,required=False,max_length=2000)
    gstin = forms.CharField(max_length=15,required=False)
    mode = forms.ChoiceField(choices=VendorProfile._meta.get_field("mode").choices,initial="both",required=False)
    def clean_username(self):
        value = get_user_model().normalize_username(self.cleaned_data["username"]).lower()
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

def managed_vendor(user):
    return user.groups.filter(name="Vendor").exists() and not user.groups.filter(name="Purchase").exists()

def ambiguous_vendor(user):
    return user.groups.filter(name="Vendor").exists() and not managed_vendor(user)

def suspend(actor, user, profile):
    """Caller holds the user lock; do not delete or reassign historical records."""
    user.is_active = False
    remember_password(user)
    user.set_unusable_password()
    user.save(update_fields=["is_active", "password"])
    if profile is not None:
        profile.active = False
        profile.save(update_fields=["active"])
    from config.session_security import revoke_all
    revoke_all(actor, user, reason="account_disabled")
    activity_audit.account(actor=actor,target=user,action="account_disabled")

def apply_reset(actor, user, password):
    reset_password(user, password, actor=actor)
    user.groups.add(Group.objects.get_or_create(name="Password change required")[0])
    from config.catalog.notifications import notify_admin
    notify_admin("Password reset: "+user.username)
    activity_audit.account(actor=actor,target=user,action="password_reset")

@never_cache
@require_http_methods(["GET","POST"])
def accounts(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if not request.user.is_superuser or not request.user.is_active:
        return HttpResponseForbidden("Administrator access required.")
    if request.method=="POST" and not request.is_secure():
        return HttpResponseForbidden("Account changes require HTTPS.")
    if request.method=="POST" and request.POST.get("operation","create") not in ("create","profile","reset"):
        return HttpResponseBadRequest("Unknown account operation.")
    if request.method=="POST" and request.POST.get("operation") in ("profile","reset"):
        if request.POST["operation"]=="reset" and not authorize_admin_reset(request):
            return HttpResponseForbidden("Recent MFA sign-in, administrator password and identity verification required.")
        from config.catalog.views import ProfileForm
        try:
            target_id = int(request.POST.get("user_id", ""))
            if not 0 < target_id <= 2**63-1:
                raise ValueError
        except (TypeError, ValueError):
            return HttpResponseBadRequest("Invalid account.")
        with transaction.atomic():
            target=get_object_or_404(get_user_model().objects.select_for_update(),pk=target_id,is_superuser=False,is_staff=False)
            if request.POST["operation"]=="profile":
                if not managed_vendor(target):
                    return HttpResponseForbidden("Vendor access required.")
                profile=VendorProfile.objects.filter(user=target).first()
                edit_form=ProfileForm(request.POST,instance=profile)
                if edit_form.is_valid():
                    # Editing details is never an activation operation.
                    record=edit_form.save(commit=False)
                    record.user=target
                    record.active=bool(profile and profile.active and target.is_active)
                    record.save()
                    if not record.active and target.is_active:
                        # Repair an inconsistent active account without activating it.
                        suspend(request.user,target,record)
                    target.first_name=record.contact_person
                    target.save(update_fields=["first_name"])
                    activity_audit.account(actor=request.user,target=target,action="vendor_profile_updated")
                    return redirect("manage_accounts")
            else:
                if ambiguous_vendor(target):
                    return HttpResponseForbidden("Conflicting account roles require correction.")
                edit_form=ResetForm(request.POST)
                if edit_form.is_valid():
                    try:
                        apply_reset(request.user,target,edit_form.cleaned_data["password"])
                    except forms.ValidationError as exc:
                        edit_form.add_error("password",exc)
                    else:
                        return redirect("manage_accounts")
            return render(request,"accounts/manage.html",{"form":AccountForm(),"accounts":get_user_model().objects.filter(is_superuser=False).select_related("vendorprofile").prefetch_related("groups"),"edit_errors":edit_form.errors},status=400)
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
    if not request.user.is_authenticated or not request.user.is_superuser or not request.user.is_active:
        return HttpResponseForbidden("Administrator access required.")
    if not request.is_secure():
        return HttpResponseForbidden("Account changes require HTTPS.")
    # A legacy action-less request can only suspend, never activate.
    action=request.POST.get("action","suspend")
    if action not in ("activate","suspend"):
        return HttpResponseBadRequest("Unknown lifecycle action.")
    with transaction.atomic():
        user = get_object_or_404(get_user_model().objects.select_for_update(), pk=user_id, is_superuser=False, is_staff=False)
        if ambiguous_vendor(user):
            return HttpResponseForbidden("Conflicting account roles require correction.")
        profile=VendorProfile.objects.filter(user=user).first()
        if action=="activate":
            if managed_vendor(user) and (profile is None or not all(
                value.strip() for value in (profile.business_name,profile.contact_person,profile.phone))
                or profile.mode not in ("central","direct","both")):
                return HttpResponse("Complete the vendor profile before activation.",status=409)
            if user.is_active and (profile is None or profile.active):
                return redirect("manage_accounts")
            if not user.has_usable_password():
                return HttpResponse("Reset the password before activation.",status=409)
            from config.session_security import revoke_all
            revoke_all(request.user,user,reason="account_enabled")
            user.groups.add(Group.objects.get_or_create(name="Password change required")[0])
            user.is_active=True
            user.save(update_fields=["is_active"])
            if profile is not None:
                profile.active=True
                profile.save(update_fields=["active"])
            activity_audit.account(actor=request.user,target=user,action="account_enabled")
        else:
            if not user.is_active and (profile is None or not profile.active):
                return redirect("manage_accounts")
            suspend(request.user,user,profile)
        from config.catalog.notifications import notify_admin
        notify_admin(("Account enabled: " if action=="activate" else "Account disabled: ")+user.username)
    return redirect("manage_accounts")

class ResetForm(forms.Form):
    password = forms.CharField(widget=forms.PasswordInput, strip=False)

@never_cache
@require_http_methods(["GET","POST"])
def reset_account(request, user_id):
    if not request.user.is_authenticated or not request.user.is_superuser or not request.user.is_active:
        return HttpResponseForbidden("Administrator access required.")
    user = get_object_or_404(get_user_model(), pk=user_id, is_superuser=False, is_staff=False)
    if request.method == "POST" and not request.is_secure():
        return HttpResponseForbidden("Account changes require HTTPS.")
    form = ResetForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        if not authorize_admin_reset(request):
            return HttpResponseForbidden("Recent MFA sign-in, administrator password and identity verification required.")
        with transaction.atomic():
            user = get_object_or_404(get_user_model().objects.select_for_update(), pk=user_id, is_superuser=False, is_staff=False)
            if ambiguous_vendor(user):
                return HttpResponseForbidden("Conflicting account roles require correction.")
            try:
                apply_reset(request.user,user,form.cleaned_data["password"])
            except forms.ValidationError as exc:
                form.add_error("password", exc)
            else:
                return redirect("manage_accounts")
    return render(request,"accounts/reset.html",{"form":form,"target":user})
