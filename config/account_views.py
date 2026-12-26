from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.shortcuts import render, redirect
from django.db import transaction, connection
from config.catalog.models import LoginThrottle
from django.utils import timezone
from django.utils.crypto import salted_hmac
from datetime import timedelta
from django.http import HttpResponse

def reserve_login_attempt(request):
    """Fixed 15-minute account window; serialize reservations across workers."""
    username = request.POST.get("username", "").strip().casefold()
    key = salted_hmac("portal-login-throttle", username, algorithm="sha256").hexdigest()
    lock_id = int(key[:16], 16) - (1 << 63)
    now = timezone.now()
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock_id])
        LoginThrottle.objects.filter(expires__lte=now).delete()
        record = LoginThrottle.objects.filter(key=key).first()
        count = 0
        if record and record.expires > now:
            count = record.count
        if count >= 10:
            return False
        LoginThrottle.objects.update_or_create(key=key, defaults={
            "count": count + 1,
            "expires": record.expires if count else now + timedelta(minutes=15),
        })
    return True

from django.views.decorators.http import require_POST, require_http_methods
from django.views.decorators.cache import never_cache

@never_cache
@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST" and not reserve_login_attempt(request):
        response = HttpResponse("Too many sign-in attempts. Try again in 15 minutes.", status=429)
        response["Retry-After"] = "900"
        return response
    form = AuthenticationForm(request, data=request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        from config.mfa import start_password_login
        return start_password_login(request, form.get_user())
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
    from config.vendor_access import visible_notifications
    return render(request, "accounts/dashboard.html", {"unread":visible_notifications(request.user).filter(read=False).count()})

@require_POST
@login_required
def sign_out(request):
    logout(request)
    return redirect("login")
