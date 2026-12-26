"""Central credential mutation and server-side authenticated session deadlines."""
import time
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.hashers import check_password, is_password_usable
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.utils import timezone

START = "portal_session_started"
LAST = "portal_session_last_seen"
HISTORY_RETENTION = 10

def validate_replacement(user, password):
    """Caller holds the user row lock for existing accounts."""
    validate_password(password, user)
    from config.catalog.models import PasswordHistory
    if is_password_usable(user.password) and check_password(password, user.password):
        raise ValidationError("Choose a password different from your current password.")
    if any(check_password(password, item) for item in
           PasswordHistory.objects.filter(user=user).order_by("-pk").values_list("encoded", flat=True)[:settings.PORTAL_PASSWORD_HISTORY]):
        raise ValidationError("Choose a password not recently used.")

def remember_password(user):
    """Store only a prior Django hash, not the plaintext. Caller locks user."""
    from config.catalog.models import PasswordHistory
    if is_password_usable(user.password) and user.password:
        PasswordHistory.objects.create(user=user, encoded=user.password)
        retained = list(PasswordHistory.objects.filter(user=user).order_by("-pk").values_list("pk", flat=True)[:HISTORY_RETENTION])
        PasswordHistory.objects.filter(user=user).exclude(pk__in=retained).delete()

def reset_password(user, password, actor=None):
    validate_replacement(user, password)
    remember_password(user)
    user.set_password(password)
    user.save(update_fields=["password"])
    from config.session_security import revoke_all
    revoke_all(actor or user,user,reason="password_reset")

class MaximumLengthValidator:
    def validate(self, password, user=None):
        if len(password) > 128:
            raise ValidationError("Password must contain at most 128 characters.", code="password_too_long")
    def get_help_text(self):
        return "Your password must contain at most 128 characters."

def start_session(request):
    now = int(time.time())
    request.session[START] = now
    request.session[LAST] = now
    request.session.set_expiry(timezone.now() + timedelta(seconds=settings.SESSION_COOKIE_AGE))

class SessionDeadlineMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
    def __call__(self, request):
        return self.get_response(request)
    def process_view(self, request, view_func, view_args, view_kwargs):
        if not request.user.is_authenticated or request.resolver_match.view_name in {"health"}:
            return None
        now = int(time.time())
        # Legacy sessions are adopted once; their remaining cookie expiry is
        # never extended beyond the new absolute lifetime.
        start = request.session.get(START)
        last = request.session.get(LAST)
        if start is None and last is None:
            from django.contrib.sessions.models import Session
            expiry = Session.objects.filter(session_key=request.session.session_key).values_list("expire_date", flat=True).first()
            remaining = min(settings.SESSION_COOKIE_AGE, int((expiry-timezone.now()).total_seconds())) if expiry else 0
            if remaining <= 0:
                from config.session_security import end_current
                try:
                    end_current(request,"expired")
                finally:
                    logout(request)
                return redirect("login")
            request.session[START] = now - (settings.SESSION_COOKIE_AGE - remaining)
            request.session[LAST] = now
            request.session.set_expiry(timezone.now() + timedelta(seconds=remaining))
            return None
        if (type(start) is not int or type(last) is not int or
                not start <= last <= now or
                now - start >= settings.SESSION_COOKIE_AGE or
                now - last >= settings.PORTAL_SESSION_IDLE_SECONDS):
            from config.session_security import end_current
            try:
                end_current(request,"expired")
            finally:
                logout(request)
            return redirect("login")
        # Second-resolution activity tracking avoids shortening the configured idle window.
        if now > last:
            request.session[LAST] = now
        return None

def authorize_admin_reset(request):
    """Requires current MFA, fresh sign-in, HTTPS, password and identity confirmation."""
    from config import mfa
    from django.db import transaction
    from config.catalog.models import MFAState
    if (not request.is_secure() or not request.user.is_superuser or not mfa.recent(request)
            or request.POST.get("identity_confirmed") != "yes"):
        return False
    with transaction.atomic():
        admin = MFAState.objects.select_for_update().get(pk=mfa.get_state(request.user).pk)
        if mfa.limited(admin) or not mfa.enrolled(admin) or request.session.get(mfa.VERIFIED_KEY) != admin.version:
            return False
        if not request.user.check_password(request.POST.get("admin_password", "")):
            mfa.failure(admin, request.user)
            return False
        return True
