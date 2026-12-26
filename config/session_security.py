"""Server-side session inventory and revocation, independent of cookie deletion."""
from datetime import datetime, timezone as utc, timedelta
import uuid

from django.conf import settings
from django.contrib.auth import logout
from django.db import transaction
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.crypto import salted_hmac, constant_time_compare

from config import audit
from config.audit_format import envelope
from config.catalog.models import PortalSession, SessionControl, MFAState
from config.password_security import START, LAST

SESSION_ID = "portal_session_id"


def _hash(purpose,value):
    return salted_hmac("portal-session-"+purpose,value,algorithm="sha256").hexdigest()


def key_digest(request):
    key=request.session.session_key
    return _hash("key-v1",key) if key else None


def auth_digest(user):
    return _hash("auth-v1",user.get_session_auth_hash())


def _metadata(request):
    # Coarse labels only; no raw UA, IP address, location or fingerprinting.
    ua=request.META.get("HTTP_USER_AGENT","")[:512].lower()
    browser=next((label for token,label in (("edg/","Edge"),("edga/","Edge"),("edgios/","Edge"),("opr/","Opera"),
        ("fxios/","Firefox"),("firefox/","Firefox"),("crios/","Chrome"),("chrome/","Chrome"),("safari/","Safari")) if token in ua),"Unknown")
    device=next((label for token,label in (("android","Android"),("iphone","iOS"),("ipad","iOS"),
        ("windows","Windows"),("macintosh","macOS"),("linux","Linux")) if token in ua),"Unknown")
    return browser,device


def _control(user):
    # Serializes new/adopted sessions with bulk revocation for this user.
    return SessionControl.objects.select_for_update().get_or_create(user=user)[0]


def _time(value):
    return datetime.fromtimestamp(value,tz=utc.utc)


def _event(actor,user,action,row=None,details=None):
    audit.append(envelope(action,actor.pk,"portal_session" if row else "account",row.pk if row else user.pk,
        timezone.now(),details={"user_id":user.pk,**(details or {})}))


def _new(request,user,action):
    browser,device=_metadata(request)
    row=PortalSession.objects.create(user=user,key_digest=key_digest(request),auth_digest=auth_digest(user),
        mfa_version=request.session.get("mfa_version",0),browser=browser,device=device,
        started=_time(request.session[START]),last_seen=_time(request.session[LAST]),
        expires=min(_time(request.session[START])+timedelta(seconds=settings.SESSION_COOKIE_AGE),request.session.get_expiry_date()))
    request.session[SESSION_ID]=str(row.pk)
    _event(user,user,action,row)
    return row


@transaction.atomic
def register_login(request,user):
    """Call only after the complete successful login (including required MFA)."""
    _control(user)
    return _new(request,user,"session_registered")


def _find(request,user):
    digest=key_digest(request)
    if not digest:
        return None
    raw=request.session.get(SESSION_ID)
    if raw is None:
        return PortalSession.objects.filter(key_digest=digest,user=user).first()
    try:
        pk=uuid.UUID(str(raw))
    except (ValueError,TypeError):
        return None
    return PortalSession.objects.filter(pk=pk,user=user).first()


@transaction.atomic
def ensure(request,user):
    control=_control(user)
    row=_find(request,user)
    digest=key_digest(request)
    if row is None:
        # A marker that no longer resolves (e.g. restored/pruned registry) must not be adopted.
        if request.session.get(SESSION_ID) is not None or control.reject_legacy or not digest:
            return None
        # Do not adopt a digest already associated with another user.
        if PortalSession.objects.filter(key_digest=digest).exists():
            return None
        return _new(request,user,"session_legacy_adopted")
    if (row.revoked is not None or not constant_time_compare(row.key_digest,digest or "")
            or not constant_time_compare(row.auth_digest,auth_digest(user))
            or row.mfa_version!=request.session.get("mfa_version",0)
            or row.expires<=timezone.now()
            or row.last_seen<=timezone.now()-timedelta(seconds=settings.PORTAL_SESSION_IDLE_SECONDS)):
        return None
    if request.session.get(SESSION_ID) is None:
        request.session[SESSION_ID]=str(row.pk)
    seen=_time(request.session[LAST])
    if seen>row.last_seen:
        row.last_seen=seen
        row.save(update_fields=["last_seen"])
    return row


@transaction.atomic
def rebind(request,user):
    """Preserve identity across legitimate password/MFA key rotation. Revocation wins."""
    _control(user)
    raw=request.session.get(SESSION_ID)
    if not raw or not key_digest(request):
        return False
    row=PortalSession.objects.select_for_update().filter(pk=raw,user=user,revoked__isnull=True).first()
    if not row or row.expires<=timezone.now():
        return False
    row.key_digest=key_digest(request)
    row.auth_digest=auth_digest(user)
    row.mfa_version=request.session.get("mfa_version",0)
    row.save(update_fields=["key_digest","auth_digest","mfa_version"])
    _event(user,user,"session_binding_updated",row)
    return True


@transaction.atomic
def end_current(request,reason):
    user=request.user
    if not user.is_authenticated:
        return
    _control(user)
    row=_find(request,user)
    if row and row.revoked is None and constant_time_compare(row.key_digest,key_digest(request) or ""):
        row.revoked=timezone.now()
        row.ended_reason=reason
        row.save(update_fields=["revoked","ended_reason"])
        _event(user,user,"session_ended",row,{"reason":reason})


def active_sessions(user):
    from config.mfa import requires_mfa, enrolled
    mfa_state=MFAState.objects.filter(user=user).first()
    state=mfa_state.version if mfa_state else 0
    now=timezone.now()
    if not user.is_active or (requires_mfa(user,mfa_state) and not enrolled(mfa_state)):
        return PortalSession.objects.none()
    return PortalSession.objects.filter(user=user,revoked__isnull=True,expires__gt=now,
        last_seen__gt=now-timedelta(seconds=settings.PORTAL_SESSION_IDLE_SECONDS),
        auth_digest=auth_digest(user),mfa_version=state)


def _authorized(actor,user):
    return actor.is_authenticated and actor.is_active and (actor.pk==user.pk or (actor.is_superuser and not user.is_superuser and not user.is_staff))


@transaction.atomic
def revoke_one(actor,user,pk):
    if not _authorized(actor,user):
        raise PermissionError("Session revocation not authorized.")
    _control(user)
    row=PortalSession.objects.select_for_update().filter(user=user,pk=pk).first()
    if row is None:
        return False
    if row.revoked is None:
        row.revoked=timezone.now()
        row.ended_reason="revoked"
        row.save(update_fields=["revoked","ended_reason"])
        _event(actor,user,"session_revoked",row)
    return True


@transaction.atomic
def revoke_all(actor,user,except_id=None,reason="bulk_revoked"):
    if not _authorized(actor,user) or (except_id is not None and actor.pk!=user.pk):
        raise PermissionError("Session revocation not authorized.")
    control=_control(user)
    control.reject_legacy=True
    control.save(update_fields=["reject_legacy"])
    rows=PortalSession.objects.filter(user=user,revoked__isnull=True)
    if except_id is not None:
        rows=rows.exclude(pk=except_id)
    count=rows.update(revoked=timezone.now(),ended_reason=reason)
    _event(actor,user,"sessions_revoked",details={"count":count,"except_id":str(except_id) if except_id else None,"reason":reason})
    return count


class SessionRegistryMiddleware:
    def __init__(self,get_response):
        self.get_response=get_response
    def __call__(self,request):
        return self.get_response(request)
    def process_view(self,request,view_func,view_args,view_kwargs):
        if not request.user.is_authenticated or request.resolver_match.view_name=="health":
            return None
        row=ensure(request,request.user)
        if row is None:
            logout(request)
            return redirect("login")
        request.portal_session=row
        return None
