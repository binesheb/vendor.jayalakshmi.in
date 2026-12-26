"""Explicit bearer credentials; never install a bearer as a Django session user."""
import hashlib
import re
import secrets
import uuid
from datetime import timedelta
from functools import wraps

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache

from config import audit
from config.audit_format import envelope
from config.catalog.models import APICredential
from config.rbac import internal

# Only approved, implemented scopes may be issued. No wildcard or business data scopes.
SCOPES = {
    "identity:read": "Read this credential's own identity and expiry",
    "service:read": "Read authenticated API service status",
}
MAX_DAYS = 90
TOKEN = re.compile(r"vp1\.([0-9a-f]{32})\.([A-Za-z0-9_-]{43})", re.ASCII)


def eligible(user):
    return (user.is_active and not user.is_superuser and not user.is_staff
            and not user.groups.filter(name__in=["Vendor", "Password change required"]).exists()
            and internal(user))


def _manager(actor):
    return actor.is_authenticated and actor.is_active and actor.is_superuser


def _digest(secret):
    # A uniformly random 256-bit secret is not a human password.
    return hashlib.sha256(secret.encode("ascii")).hexdigest()


def _event(actor, row, action):
    audit.append(envelope(action, actor.pk, "api_credential", row.pk, timezone.now(),
                          details={"owner_id": row.owner_id, "scopes": row.scopes,
                                   "expires": row.expires.isoformat()}))


@transaction.atomic
def issue(actor, owner, label, scopes, days):
    if not _manager(actor):
        raise ValidationError("Credential administration is restricted.")
    owner = get_user_model().objects.select_for_update().get(pk=owner.pk)
    if not eligible(owner):
        raise ValidationError("Select an active, unrestricted internal account.")
    if (not isinstance(label, str) or not label.strip() or len(label.strip()) > 80
            or type(days) is not int or not 1 <= days <= MAX_DAYS
            or not isinstance(scopes, (tuple, list)) or not scopes
            or any(not isinstance(scope, str) or scope not in SCOPES for scope in scopes)):
        raise ValidationError("Invalid credential settings.")
    secret = secrets.token_urlsafe(32)
    row = APICredential.objects.create(owner=owner, created_by=actor, label=label.strip(),
        secret_digest=_digest(secret), scopes=sorted(set(scopes)),
        expires=timezone.now() + timedelta(days=days))
    _event(actor, row, "api_credential_created")
    return row, f"vp1.{row.pk.hex}.{secret}"


@transaction.atomic
def revoke(actor, pk):
    if not _manager(actor):
        raise ValidationError("Credential administration is restricted.")
    row = APICredential.objects.select_for_update().get(pk=pk)
    if row.revoked is None:
        row.revoked = timezone.now()
        row.revoked_by = actor
        row.save(update_fields=["revoked", "revoked_by"])
        _event(actor, row, "api_credential_revoked")
    return row


def _unauthorized():
    response = JsonResponse({"error": "invalid_credential"}, status=401)
    response["WWW-Authenticate"] = 'Bearer realm="vendor-api"'
    return response


def requires_scope(scope):
    """Guard a bearer-only API operation, holding the row lock through the view.

    Future business operations must additionally enforce object ownership, current RBAC
    and departmental/showroom scope; this guard does not grant business authorization.
    """
    if scope not in SCOPES:
        raise ValueError("Unregistered API scope")

    def decorate(view):
        @never_cache
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.is_secure():
                return JsonResponse({"error": "https_required"}, status=403)
            if request.method != "GET":
                response = JsonResponse({"error": "method_not_allowed"}, status=405)
                response["Allow"] = "GET"
                return response
            header = request.headers.get("Authorization", "")
            if len(header) > 100 or not header.startswith("Bearer "):
                return _unauthorized()
            match = TOKEN.fullmatch(header[7:])
            if not match:
                return _unauthorized()
            pk = uuid.UUID(hex=match[1])
            with transaction.atomic():
                row = APICredential.objects.select_for_update().filter(pk=pk).first()
                actual = row.secret_digest if row else "0" * 64
                if not constant_time_compare(actual, _digest(match[2])) or row is None:
                    return _unauthorized()
                if row.revoked is not None or row.expires <= timezone.now() or not eligible(row.owner):
                    return _unauthorized()
                if (not isinstance(row.scopes, list) or any(s not in SCOPES for s in row.scopes if isinstance(s, str))
                        or any(not isinstance(s, str) for s in row.scopes) or scope not in row.scopes):
                    return JsonResponse({"error": "insufficient_scope"}, status=403)
                # Do not replace request.user; explicit credential and principal only.
                return view(request, row, *args, **kwargs)
        return wrapped
    return decorate


@requires_scope("identity:read")
def identity(request, credential):
    return JsonResponse({"credential_id": str(credential.pk), "owner_id": credential.owner_id,
        "scopes": credential.scopes, "expires": credential.expires.isoformat()})


@requires_scope("service:read")
def status(request, credential):
    return JsonResponse({"status": "ok", "version": "v1"})
