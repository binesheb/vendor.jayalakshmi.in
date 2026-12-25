from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.shortcuts import render, redirect
from django.db import transaction
from django.views.decorators.http import require_POST, require_http_methods
from django.views.decorators.cache import never_cache

@never_cache
@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = AuthenticationForm(request, data=request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        return redirect("dashboard")
    return render(request, "accounts/form.html", {"form": form, "title": "Sign in"})

@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def change_password(request):
    form = PasswordChangeForm(request.user, request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            user.groups.remove(*user.groups.filter(name="Password change required"))
        update_session_auth_hash(request, user)
        return redirect("dashboard")
    return render(request, "accounts/form.html", {"form": form, "title": "Change password"})

@never_cache
@login_required
@require_http_methods(["GET", "HEAD"])
def dashboard(request):
    # Initial bootstrap accounts must change their password before dashboard access.
    if request.user.groups.filter(name="Password change required").exists():
        return redirect("change_password")
    return render(request, "accounts/dashboard.html")

@require_POST
@login_required
def sign_out(request):
    logout(request)
    return redirect("login")
