"""Database-backed login admission and pseudonymous security events."""
from datetime import timedelta
from ipaddress import ip_address, ip_network
from math import ceil
from unicodedata import normalize
from typing import NamedTuple

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from config.catalog.models import LoginThrottle, LoginSecurityEvent


def canonical_ip(value):
    try:
        addr = ip_address(value)
        if getattr(addr, "scope_id", None):
            return None
        return str(getattr(addr, "ipv4_mapped", None) or addr)
    except (ValueError, TypeError):
        return None


def client_bucket(request):
    peer = canonical_ip(request.META.get("REMOTE_ADDR"))
    # Never trust X-Forwarded-For, nor X-Real-IP from an untrusted peer.
    if peer in settings.PORTAL_LOGIN_TRUSTED_PROXIES:
        peer = canonical_ip(request.META.get("HTTP_X_REAL_IP")) or peer
    if not peer:
        return "unknown"
    addr = ip_address(peer)
    return str(ip_network(f"{addr}/64", strict=False)) if addr.version == 6 else str(addr)


def fingerprint(purpose, value):
    return salted_hmac(purpose, value, algorithm="sha256").hexdigest()


def account_key(username):
    return fingerprint("portal-login-throttle", normalize("NFKC", username).strip().casefold())


def address_key(request):
    return fingerprint("portal-login-ip-v1", client_bucket(request))


class Admission(NamedTuple):
    allowed: bool
    retry_after: int
    account: str
    client: str


def _lock(keys):
    # Stable ordering prevents overlapping account/IP requests from deadlocking.
    locks = sorted({int(key[:16], 16) - (1 << 63) for key in keys})
    with connection.cursor() as cursor:
        for lock in locks:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock])


def _increment(key, row, now, window):
    if row and row.expires > now:
        row.count += 1
        row.save(update_fields=["count"])
        return row
    if row:
        row.count = 1
        row.expires = now + timedelta(seconds=window)
        row.blocked_logged = False
        row.save(update_fields=["count", "expires", "blocked_logged"])
        return row
    return LoginThrottle.objects.create(key=key, count=1, expires=now+timedelta(seconds=window))


def _at_limit(row, limit, now):
    return bool(row and row.expires > now and row.count >= limit)


def record(admission, kind):
    LoginSecurityEvent.objects.create(kind=kind, account_key=admission.account, client_key=admission.client)


def reserve(request):
    username = request.POST.get("username", "")
    account = account_key(username)
    client = address_key(request)
    keys = (account, client)
    window = settings.PORTAL_LOGIN_WINDOW_SECONDS
    with transaction.atomic():
        _lock(keys)
        now = timezone.now()  # measure after acquiring locks
        state = {item.pk: item for item in LoginThrottle.objects.select_for_update().filter(pk__in=keys).order_by("pk")}
        a, ip = state.get(account), state.get(client)
        account_block = _at_limit(a, settings.PORTAL_LOGIN_ACCOUNT_LIMIT, now)
        ip_block = _at_limit(ip, settings.PORTAL_LOGIN_IP_LIMIT, now)
        # Even account-blocked requests consume the address budget, but an
        # address-blocked request never creates/charges a new account bucket.
        if not ip_block:
            _increment(client, ip, now, window)
            if not account_block:
                _increment(account, a, now, window)
        blocked = [(a, "account_throttled")] if account_block else []
        if ip_block:
            blocked.append((ip, "ip_throttled"))
        retry = max((ceil((item.expires-now).total_seconds()) for item, _ in blocked), default=0)
        result = Admission(not blocked, retry, account, client)
        for item, kind in blocked:
            if not item.blocked_logged:
                record(result, kind)
                item.blocked_logged = True
                item.save(update_fields=["blocked_logged"])
    prune_expired()
    return result


def prune_expired():
    """Bounded opportunistic cleanup; skip buckets in use by other workers."""
    with transaction.atomic():
        expired = list(LoginThrottle.objects.select_for_update(skip_locked=True)
                       .filter(expires__lte=timezone.now()).order_by("expires", "pk").values_list("pk", flat=True)[:50])
        if expired:
            LoginThrottle.objects.filter(pk__in=expired).delete()


def reserve_password_change(identity):
    # Keep the SRM-013 independent account-specific 10/15-minute policy.
    key = fingerprint("portal-login-throttle", identity)
    with transaction.atomic():
        _lock([key])
        now = timezone.now()
        row = LoginThrottle.objects.select_for_update().filter(pk=key).first()
        allowed = not _at_limit(row, 10, now)
        if allowed:
            _increment(key, row, now, 900)
    prune_expired()
    return allowed
