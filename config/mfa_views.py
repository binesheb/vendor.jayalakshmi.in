"""MFA views use one password-bound ticket and transactional factor updates."""
import hashlib
import json
import os
from urllib.parse import urlsplit

import pyotp
import webauthn
from webauthn.helpers import base64url_to_bytes
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor, UserVerificationRequirement,
)
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction, IntegrityError
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from config import mfa
from config.catalog.models import MFAState, MFAPasskey, MFARolePolicy

def _id(value):
    try:
        number = int(value)
        return number if 0 < number < 2**63 else 0
    except (ValueError, TypeError):
        return 0

def invalid():
    return HttpResponseForbidden("Authentication challenge expired or invalid. Sign in again.")

def _context(request, ticket, state, user, **extra):
    active = mfa.enrolled(state)
    can_enroll = request.user.is_authenticated and mfa.recent(request) or not active
    return render(request, "accounts/mfa.html", {
        "challenge": True, "enrolled": active, "can_enroll": can_enroll,
        "has_totp": bool(state.totp_secret), "has_passkey": state.passkeys.exists(),
        "secret": mfa.decrypt_secret(ticket.pending_totp) if ticket.pending_totp else None,
        **extra,
    })

def _success(request, ticket, state, user, codes=None):
    mfa.complete(request, ticket, state, user)
    if codes:
        return render(request, "accounts/mfa.html", {"codes": codes})
    return redirect("dashboard")

def _enrollment_success(request, ticket, state, user, first):
    state.force_enrollment = False
    state.version += 1
    state.save(update_fields=["force_enrollment", "version"])
    codes = mfa.new_recovery_codes(state) if first else None
    response = _success(request, ticket, state, user, codes)
    mfa.audit(user, "mfa_factor_enrolled")
    return response

@never_cache
@require_http_methods(["GET", "POST"])
def challenge(request):
    if not request.is_secure():
        return HttpResponseForbidden("MFA requires HTTPS.")
    with transaction.atomic():
        ctx = mfa.locked_context(request)
        if not ctx:
            return invalid()
        ticket, state, user = ctx
        if request.method == "GET":
            return _context(request, ticket, state, user)
        if mfa.limited(state):
            return render(request, "accounts/mfa.html", {"error": "Too many attempts. Try again in 15 minutes."}, status=429)
        action = request.POST.get("action")
        code = request.POST.get("code", "").strip().lower()
        can_enroll = (request.user.is_authenticated and mfa.recent(request)) or not mfa.enrolled(state)
        if action == "totp_setup" and can_enroll and not state.totp_secret:
            ticket.pending_totp = mfa.encrypt_secret(pyotp.random_base32())
            ticket.save(update_fields=["pending_totp"])
            return _context(request, ticket, state, user)
        if action == "totp_enroll" and can_enroll and not state.totp_secret and ticket.pending_totp:
            if mfa.verify_totp(state, ticket.pending_totp, code):
                first = not mfa.enrolled(state)
                state.totp_secret = ticket.pending_totp
                state.save(update_fields=["totp_secret", "last_totp_step"])
                return _enrollment_success(request, ticket, state, user, first)
        elif action == "totp" and mfa.verify_totp(state, state.totp_secret, code):
            state.save(update_fields=["last_totp_step"])
            return _success(request, ticket, state, user)
        elif action == "recovery" and mfa.enrolled(state) and mfa.consume_recovery(state, code):
            response = _success(request, ticket, state, user)
            mfa.audit(user, "mfa_recovery_used")
            return response
        mfa.failure(state, user)
        return _context(request, ticket, state, user, error="Invalid authentication or action.")

def _rp(request):
    rp = os.environ.get("MFA_RP_ID", "vendor.jayalakshmi.in")
    origin = os.environ.get("MFA_ORIGIN", "https://vendor.jayalakshmi.in")
    parsed = urlsplit(origin)
    if (not request.is_secure() or parsed.scheme != "https" or parsed.hostname != rp
            or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment
            or request.get_host().lower() != parsed.netloc.lower()):
        return None
    return rp, origin

def _error(message="Passkey operation failed.", status=400):
    return JsonResponse({"error": message}, status=status)

@never_cache
@require_POST
def passkey_options(request, kind):
    rp = _rp(request)
    if not rp:
        return _error("Passkeys require the configured HTTPS origin.")
    with transaction.atomic():
        ctx = mfa.locked_context(request)
        if not ctx:
            return _error(status=403)
        ticket, state, user = ctx
        if mfa.limited(state):
            return _error(status=429)
        ids = [PublicKeyCredentialDescriptor(id=bytes(p.credential_id)) for p in state.passkeys.all()]
        if kind == "register" and ((request.user.is_authenticated and mfa.recent(request)) or not mfa.enrolled(state)):
            options = webauthn.generate_registration_options(
                rp_id=rp[0], rp_name="Jayalakshmi Vendor Portal", user_id=str(user.pk).encode(),
                user_name=user.get_username(), exclude_credentials=ids,
                authenticator_selection=AuthenticatorSelectionCriteria(user_verification=UserVerificationRequirement.REQUIRED),
            )
        elif kind == "authenticate" and ids:
            options = webauthn.generate_authentication_options(
                rp_id=rp[0], allow_credentials=ids, user_verification=UserVerificationRequirement.REQUIRED,
            )
        else:
            return _error(status=403)
        ticket.challenge = options.challenge
        ticket.challenge_kind = kind
        ticket.save(update_fields=["challenge", "challenge_kind"])
        return JsonResponse(json.loads(webauthn.options_to_json(options)))

@never_cache
@require_POST
def passkey_verify(request, kind):
    rp = _rp(request)
    if not rp or len(request.body) > 131072:
        return _error()
    with transaction.atomic():
        ctx = mfa.locked_context(request)
        if not ctx:
            return _error(status=403)
        ticket, state, user = ctx
        if mfa.limited(state):
            return _error(status=429)
        if not ticket.challenge or ticket.challenge_kind != kind:
            return _error(status=403)
        # Consume this challenge even on an invalid response.
        expected = bytes(ticket.challenge)
        ticket.challenge = None
        ticket.challenge_kind = ""
        ticket.save(update_fields=["challenge", "challenge_kind"])
        try:
            credential = json.loads(request.body)
            if kind == "register" and ((request.user.is_authenticated and mfa.recent(request)) or not mfa.enrolled(state)):
                result = webauthn.verify_registration_response(
                    credential=credential, expected_challenge=expected, expected_rp_id=rp[0],
                    expected_origin=rp[1], require_user_verification=True,
                )
                first = not mfa.enrolled(state)
                with transaction.atomic():
                    MFAPasskey.objects.create(state=state, credential_id=result.credential_id,
                        credential_hash=hashlib.sha256(result.credential_id).hexdigest(),
                        public_key=result.credential_public_key, sign_count=result.sign_count, label="Passkey")
                state.force_enrollment = False
                state.version += 1
                state.save(update_fields=["force_enrollment", "version"])
                codes = mfa.new_recovery_codes(state) if first else None
                mfa.complete(request, ticket, state, user)
                mfa.audit(user, "mfa_factor_enrolled")
                if codes:
                    return JsonResponse({"codes": codes})
                return JsonResponse({"ok": True})
            if kind == "authenticate":
                cid = base64url_to_bytes(credential["rawId"])
                row = state.passkeys.get(credential_hash=hashlib.sha256(cid).hexdigest())
                result = webauthn.verify_authentication_response(
                    credential=credential, expected_challenge=expected,
                    expected_rp_id=rp[0], expected_origin=rp[1], credential_public_key=bytes(row.public_key),
                    credential_current_sign_count=row.sign_count, require_user_verification=True,
                )
                row.sign_count = result.new_sign_count
                row.save(update_fields=["sign_count"])
                mfa.complete(request, ticket, state, user)
                return JsonResponse({"ok": True})
        except (ValueError, KeyError, TypeError, IntegrityError, MFAPasskey.DoesNotExist, webauthn.helpers.exceptions.WebAuthnException):
            pass
        mfa.failure(state, user)
        return _error()

@never_cache
@require_http_methods(["GET", "POST"])
def manage(request):
    if not request.is_secure():
        return HttpResponseForbidden("MFA requires HTTPS.")
    if not request.user.is_authenticated:
        return redirect("login")
    user = request.user
    state = mfa.get_state(user)
    if request.method == "GET":
        return render(request, "accounts/mfa.html", {"manage": True, "state": state, "required": mfa.role_required(user)})
    # Sensitive credential changes require recent password/factor sign-in and password confirmation.
    if not mfa.recent(request):
        return HttpResponseForbidden("Sign out and sign in again, then confirm your password.")
    with transaction.atomic():
        state = MFAState.objects.select_for_update().get(pk=state.pk)
        if mfa.limited(state):
            return HttpResponseForbidden("Try again later.")
        if not user.check_password(request.POST.get("password", "")):
            mfa.failure(state, user)
            return HttpResponseForbidden("Invalid password.")
        if mfa.requires_mfa(user, state) and request.session.get(mfa.VERIFIED_KEY) != state.version:
            return invalid()
        action = request.POST.get("action")
        if action == "add":
            mfa.bind_ticket(request, user)
            return redirect("mfa_challenge")
        if action == "regenerate" and mfa.enrolled(state):
            codes = mfa.new_recovery_codes(state)
            mfa.audit(user, "mfa_recovery_regenerated")
            return render(request, "accounts/mfa.html", {"codes": codes})
        factor_count = int(bool(state.totp_secret)) + state.passkeys.count()
        if action not in {"remove_totp", "remove_passkey"} or (
                factor_count <= 1 and (mfa.role_required(user) or state.force_enrollment)):
            return HttpResponseForbidden("Cannot remove the last required factor.")
        if action == "remove_totp" and state.totp_secret:
            state.totp_secret = ""
            state.last_totp_step = -1
        elif action == "remove_passkey":
            if not state.passkeys.filter(pk=_id(request.POST.get("factor"))).delete()[0]:
                return HttpResponseForbidden()
        else:
            return HttpResponseForbidden()
        state.version += 1
        state.save(update_fields=["totp_secret", "last_totp_step", "version"])
        if not mfa.enrolled(state):
            state.recovery_codes.all().delete()
        request.session[mfa.VERIFIED_KEY] = state.version
        from config.session_security import rebind
        if not rebind(request,user):
            from django.contrib.auth import logout
            logout(request)
        mfa.audit(user, "mfa_factor_removed")
        return redirect("mfa_manage")

@never_cache
@require_http_methods(["GET", "POST"])
def policy(request):
    if not request.is_secure():
        return HttpResponseForbidden("MFA requires HTTPS.")
    if not (request.user.is_authenticated and request.user.is_active and request.user.is_superuser):
        return HttpResponseForbidden()
    groups = Group.objects.exclude(name="Password change required")
    if request.method == "GET":
        overrides = dict(MFARolePolicy.objects.filter(group__in=groups).values_list("group_id", "required"))
        group_rows = [(group, overrides.get(group.pk, group.name.casefold() in mfa.DEFAULT_REQUIRED_ROLES)) for group in groups]
        return render(request, "accounts/mfa.html", {"policy": True, "groups": group_rows,
            "users": get_user_model().objects.filter(is_superuser=False, is_staff=False, is_active=True)})
    if not mfa.recent(request):
        return HttpResponseForbidden("Sign out and sign in again, then confirm your password.")
    with transaction.atomic():
        admin = MFAState.objects.select_for_update().get(pk=mfa.get_state(request.user).pk)
        if mfa.limited(admin) or request.session.get(mfa.VERIFIED_KEY) != admin.version:
            return invalid()
        if not request.user.check_password(request.POST.get("password", "")):
            mfa.failure(admin, request.user)
            return HttpResponseForbidden("Invalid password.")
        if request.POST.get("action") == "policy":
            group = groups.filter(pk=_id(request.POST.get("group"))).first()
            if not group or request.POST.get("required") not in {"yes", "no"}:
                return HttpResponseForbidden()
            MFARolePolicy.objects.update_or_create(group=group, defaults={"required": request.POST["required"] == "yes"})
            mfa.audit(request.user, "mfa_policy_changed")
        elif request.POST.get("action") == "reset":
            if request.POST.get("identity_confirmed") != "yes":
                return HttpResponseForbidden("Verify identity before assisted recovery.")
            user = get_user_model().objects.filter(pk=_id(request.POST.get("user")), is_superuser=False, is_staff=False, is_active=True).first()
            if not user:
                return HttpResponseForbidden()
            state = MFAState.objects.select_for_update().get(pk=mfa.get_state(user).pk)
            state.totp_secret = ""
            state.last_totp_step = -1
            state.force_enrollment = True
            state.version += 1
            state.save(update_fields=["totp_secret", "last_totp_step", "force_enrollment", "version"])
            state.passkeys.all().delete()
            state.recovery_codes.all().delete()
            mfa.reset_failures(state)
            from config.session_security import revoke_all
            revoke_all(request.user,user,reason="mfa_reset")
            mfa.audit(user, "mfa_admin_reset", actor=request.user)
        else:
            return HttpResponseForbidden()
        return redirect("mfa_policy")
