from config import audit as activity_audit
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.shortcuts import render, redirect
from django.db import transaction
from config import login_abuse
from django.http import HttpResponse, HttpResponseForbidden
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from config.password_security import validate_replacement, remember_password
from config.catalog.models import AuditEvent

from django.views.decorators.http import require_POST, require_http_methods
from django.views.decorators.cache import never_cache

@never_cache
@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST" and not request.is_secure():
        return HttpResponseForbidden("Sign-in requires HTTPS.")
    if request.method == "POST":
        admission = login_abuse.reserve(request)
        if not admission.allowed:
            response = HttpResponse("Too many sign-in attempts. Try again later.", status=429)
            response["Retry-After"] = str(admission.retry_after)
            return response
        form = AuthenticationForm(request, data=request.POST)
        from config.vendor_access import vendor_login_allowed
        if form.is_valid() and not vendor_login_allowed(form.get_user()):
            form.add_error(None, form.get_invalid_login_error())
        if not form.errors:
            login_abuse.record(admission, "password_verified")
            from config.mfa import start_password_login
            return start_password_login(request, form.get_user())
        login_abuse.record(admission, "password_rejected")
    else:
        form = AuthenticationForm(request)
    return render(request, "accounts/form.html", {"form": form, "title": "Sign in"})

@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def change_password(request):
    if request.method == "POST":
        if not request.is_secure():
            return HttpResponseForbidden("Password change requires HTTPS.")
        if not login_abuse.reserve_password_change("password-change:" + str(request.user.pk)):
            return HttpResponse("Too many password-change attempts. Try again in 15 minutes.", status=429)
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
            if not user.is_active or user.get_session_auth_hash() != request.user.get_session_auth_hash():
                logout(request)
                return redirect("login")
            form = PasswordChangeForm(user, request.POST)
            if form.is_valid():
                try:
                    validate_replacement(user, form.cleaned_data["new_password1"])
                except ValidationError as exc:
                    form.add_error("new_password2", exc)
                else:
                    remember_password(user)
                    user = form.save()
                    user.groups.remove(*user.groups.filter(name="Password change required"))
                    update_session_auth_hash(request, user)
                    from config.session_security import rebind, revoke_all, SESSION_ID
                    current = request.session.get(SESSION_ID)
                    if not rebind(request,user):
                        logout(request)
                        current = None
                    revoke_all(user,user,except_id=current,reason="password_changed")
                    activity_audit.account(actor=user, target=user, action="password_changed")
                    return redirect("dashboard")
    else:
        form = PasswordChangeForm(request.user)
    return render(request, "accounts/form.html", {"form": form, "title": "Change password"})

@never_cache
@login_required
@require_http_methods(["GET", "HEAD"])
def dashboard(request):
    # Initial bootstrap accounts must change their password before dashboard access.
    if request.user.groups.filter(name="Password change required").exists():
        return redirect("change_password")
    from config.vendor_access import active_vendor, visible_notifications
    return render(request, "accounts/dashboard.html", {"vendor_profile":active_vendor(request.user),"unread":visible_notifications(request.user).filter(read=False).count()})

@require_POST
@login_required
def sign_out(request):
    user = request.user
    from config.session_security import end_current
    try:
        end_current(request,"logout")
    finally:
        logout(request)
    activity_audit.account(actor=user,target=user,action="logout")
    return redirect("login")
