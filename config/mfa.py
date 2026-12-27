"""Password-bound MFA tickets, factor verification and session enforcement."""
from config import audit as activity_audit
import base64
import hashlib
import secrets
import time
from datetime import timedelta

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib.auth import get_user_model, login, logout
from django.db import transaction
from django.shortcuts import redirect
from django.http import HttpResponseForbidden
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from config.catalog.models import AuditEvent, MFAState, MFATicket, MFARolePolicy, MFARecoveryCode

TICKET_KEY = "mfa_ticket"
VERIFIED_KEY = "mfa_version"
RECENT_KEY = "mfa_recent"
TTL = timedelta(minutes=5)
DEFAULT_REQUIRED_ROLES = {"purchase", "finance", "administrator", "admin", "portal: purchase", "portal: finance", "portal: administrator", "portal: admin"}

def audit(user, action, actor=None):
    activity_audit.account(actor=actor or user, target=user, action=action)

def role_required(user):
    if user.is_superuser or user.is_staff:
        return True
    groups = list(user.groups.values_list("id", "name"))
    overrides = dict(MFARolePolicy.objects.filter(group_id__in=[pk for pk, _ in groups]).values_list("group_id", "required"))
    return any(overrides.get(pk, name.casefold() in DEFAULT_REQUIRED_ROLES) for pk, name in groups)

def enrolled(state):
    return bool(state and (state.totp_secret or state.passkeys.exists()))

def requires_mfa(user, state):
    return role_required(user) or bool(state and (state.force_enrollment or enrolled(state)))

def get_state(user):
    # All factor changes are serialized using this row.
    state, _ = MFAState.objects.get_or_create(user=user)
    return state

def _hmac(purpose, value):
    return salted_hmac("vendor-mfa-" + purpose, str(value), algorithm="sha256").hexdigest()

def _cipher():
    key = salted_hmac("vendor-mfa-totp-encryption-v1", "key", algorithm="sha256").digest()
    return Fernet(base64.urlsafe_b64encode(key))

def encrypt_secret(secret):
    return _cipher().encrypt(secret.encode()).decode()

def decrypt_secret(value):
    try:
        return _cipher().decrypt(value.encode()).decode()
    except (InvalidToken, ValueError):
        return None

def bind_ticket(request, user):
    if not request.session.session_key:
        request.session.create()
    state = get_state(user)
    now = timezone.now()
    MFATicket.objects.filter(state=state, expires__lte=now).delete()
    ticket = MFATicket.objects.create(
        state=state, session_key_digest=_hmac("session", request.session.session_key),
        auth_hash=user.get_session_auth_hash(), version=state.version, expires=now + TTL,
    )
    request.session[TICKET_KEY] = str(ticket.pk)
    return ticket

def start_password_login(request, user):
    request.session.flush()
    state = MFAState.objects.filter(user=user).first()
    if requires_mfa(user, state):
        if not request.is_secure():
            return HttpResponseForbidden("MFA requires HTTPS. Use the configured secure portal URL.")
        bind_ticket(request, user)
        return redirect("mfa_challenge")
    login(request, user)
    from config.password_security import start_session
    start_session(request)
    request.session[VERIFIED_KEY] = state.version if state else 0
    request.session[RECENT_KEY] = int(time.time())
    from config.session_security import register_login
    register_login(request,user)
    audit(user, "login_completed")
    return redirect("dashboard")

def locked_context(request):
    """Call only inside atomic; return password-bound ticket, locked state and user."""
    tid = request.session.get(TICKET_KEY)
    if not tid or not request.session.session_key:
        return None
    try:
        ticket = MFATicket.objects.select_for_update().get(pk=tid)
    except (MFATicket.DoesNotExist, ValueError):
        return None
    state = MFAState.objects.select_for_update().get(pk=ticket.state_id)
    user = get_user_model().objects.filter(pk=state.user_id, is_active=True).first()
    if (not user or ticket.used or ticket.expires <= timezone.now() or ticket.version != state.version
            or not constant_time_compare(ticket.session_key_digest, _hmac("session", request.session.session_key))
            or not constant_time_compare(ticket.auth_hash, user.get_session_auth_hash())
            or (request.user.is_authenticated and request.user.pk != user.pk)):
        return None
    from config.vendor_access import vendor_login_allowed
    if not vendor_login_allowed(user):
        return None
    return ticket, state, user

def limited(state):
    return state.retry_after is not None and state.retry_after > timezone.now()

def failure(state, user):
    now = timezone.now()
    if state.retry_after and state.retry_after <= now:
        state.failures = 0
        state.retry_after = None
    state.failures += 1
    if state.failures >= 5:
        state.retry_after = now + timedelta(minutes=15)
    state.save(update_fields=["failures", "retry_after"])
    audit(user, "mfa_failure")

def reset_failures(state):
    state.failures = 0
    state.retry_after = None
    state.save(update_fields=["failures", "retry_after"])

def verify_totp(state, encrypted, code):
    """Use a monotonically increasing counter; state must be row-locked."""
    if not encrypted or not code.isascii() or len(code) != 6 or not code.isdigit():
        return False
    secret = decrypt_secret(encrypted)
    if not secret:
        return False
    totp = pyotp.TOTP(secret)
    step = int(time.time()) // totp.interval
    for candidate in range(step - 1, step + 2):
        if candidate > state.last_totp_step and constant_time_compare(totp.at(candidate * totp.interval), code):
            state.last_totp_step = candidate
            return True
    return False

def new_recovery_codes(state):
    state.recovery_codes.all().delete()
    codes = [secrets.token_hex(10) for _ in range(10)]
    MFARecoveryCode.objects.bulk_create([MFARecoveryCode(state=state, digest=_hmac("recovery", code)) for code in codes])
    return codes

def consume_recovery(state, code):
    if len(code) != 20 or not all(c in "0123456789abcdef" for c in code):
        return False
    return bool(state.recovery_codes.filter(digest=_hmac("recovery", code)).delete()[0])

def complete(request, ticket, state, user):
    ticket.used = True
    ticket.challenge = None
    ticket.pending_totp = ""
    ticket.save(update_fields=["used", "challenge", "pending_totp"])
    reset_failures(state)
    new_login = not request.user.is_authenticated
    if new_login:
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        from config.password_security import start_session
        start_session(request)
    else:
        request.session.cycle_key()
    request.session.pop(TICKET_KEY, None)
    request.session[VERIFIED_KEY] = state.version
    request.session[RECENT_KEY] = int(time.time())
    from config.session_security import register_login, rebind
    if new_login:
        register_login(request,user)
    elif not rebind(request,user):
        logout(request)
    audit(user, "mfa_verified")

def recent(request):
    return (request.user.is_authenticated and
            0 <= time.time() - request.session.get(RECENT_KEY, 0) <= TTL.total_seconds())

class MFAEnforcementMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = request.user
        if not user.is_authenticated:
            return None
        name = request.resolver_match.view_name
        if name in {"logout", "health"}:
            return None
        state = MFAState.objects.filter(user=user).first()
        # Revocation must invalidate old sessions even when the last optional factor is removed.
        version = state.version if state else 0
        stale = request.session.get(VERIFIED_KEY, 0) != version
        incomplete = requires_mfa(user, state) and (
            not state or not enrolled(state) or request.session.get(VERIFIED_KEY) != version
        )
        if stale or incomplete:
            from config.session_security import end_current
            try:
                end_current(request,"mfa_invalidated")
            finally:
                logout(request)
            return redirect("login")
        return None
