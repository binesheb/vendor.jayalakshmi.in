"""Version 1 audit encoding. Keep unchanged for existing history and migrations."""
import hashlib
import hmac
import json
from datetime import timezone

from django.conf import settings

GENESIS = "0" * 64

def timestamp(value):
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

def digest(sequence, previous, payload):
    body = json.dumps({"version":1,"sequence":sequence,"previous":previous,"payload":payload},
                      sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("utf-8")
    key = hmac.new(settings.PORTAL_AUDIT_KEY.encode("utf-8"), b"vendor-audit-ledger-v1", hashlib.sha256).digest()
    return hmac.new(key,body,hashlib.sha256).hexdigest()

def envelope(event, actor, target_type, target_id, occurred, details=None, source=None):
    return {"event":event, "actor":actor, "target_type":target_type, "target_id":str(target_id),
            "occurred":timestamp(occurred), "details":details or {}, "source":source or {}}
