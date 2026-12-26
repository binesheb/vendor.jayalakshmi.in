"""Central append-only activity ledger, shared by business and security services."""
from django.db import transaction
from django.utils import timezone

from config.audit_format import GENESIS, digest, envelope
from config.catalog.models import AuditEvent, LoginSecurityEvent, AuditLedger, AuditHead


@transaction.atomic
def append(payload):
    # The head lock serializes event order and commits in the same business transaction.
    head, created = AuditHead.objects.select_for_update().get_or_create(pk=1)
    if created and AuditLedger.objects.exists():
        raise RuntimeError("Audit head missing; stop writes and investigate.")
    latest = AuditLedger.objects.order_by("-sequence").first()
    if ((latest is None and (head.sequence != 0 or head.digest != GENESIS)) or
            (latest is not None and (
                latest.sequence != head.sequence or latest.digest != head.digest or
                digest(latest.sequence, latest.previous, latest.payload) != latest.digest))):
        raise RuntimeError("Audit head mismatch; stop writes and investigate.")
    sequence = head.sequence + 1
    value = digest(sequence, head.digest, payload)
    entry = AuditLedger.objects.create(sequence=sequence, previous=head.digest, digest=value, payload=payload)
    head.sequence, head.digest = sequence, value
    head.save(update_fields=["sequence","digest"])
    return entry


@transaction.atomic
def account(actor, target, action):
    row = AuditEvent.objects.create(actor=actor,target=target,action=action)
    return append(envelope(action,actor.pk,"account",target.pk,row.created,source={"table":"account_audit","id":row.pk}))


@transaction.atomic
def login_event(kind, account_key, client_key):
    row = LoginSecurityEvent.objects.create(kind=kind,account_key=account_key,client_key=client_key)
    return append(envelope(kind,None,"login",row.pk,row.created,
                           details={"account_key":account_key,"client_key":client_key},
                           source={"table":"login_security","id":row.pk}))


def product(actor, item):
    # No photo bytes, product description, commercial price or arbitrary free text.
    return append(envelope("product_submitted" if item.status=="submitted" else "product_draft_saved",
                           actor.pk,"product",item.pk,timezone.now(),
                           details={"vendor_id":item.vendor_id,"status":item.status,
                                    "alternative_to":str(item.alternative_to_id) if item.alternative_to_id else None}))


def decision(row):
    return append(envelope("product_decision",row.actor_id,"product",row.product_id,row.created,
                           details={"previous":row.previous,"decision":row.decision},
                           source={"table":"decision","id":row.pk}))


def allocation(row):
    return append(envelope("allocation_confirmed" if row.confirmed else "allocation_draft_saved",
                           row.actor_id,"product",row.product_id,row.created,
                           details={"mode":row.mode,"total":row.total,"quantities":row.quantities},
                           source={"table":"allocation","id":row.pk}))


def master(actor, item, created):
    return append(envelope("master_created" if created else "master_updated",actor.pk,"master",item.pk,
                           timezone.now(),details={"kind":item.kind,"active":item.active}))


@transaction.atomic
def verify(expected=None):
    """Read-only chain verification against head and optional externally retained prefix."""
    head = AuditHead.objects.select_for_update().filter(pk=1).first()
    if not head:
        return False,"Audit head missing",None
    seq, previous = 0, GENESIS
    checkpoint_ok = expected is None or expected == (0, GENESIS)
    for row in AuditLedger.objects.order_by("sequence").iterator(chunk_size=1000):
        seq += 1
        if row.sequence!=seq or row.previous!=previous or digest(seq,previous,row.payload)!=row.digest:
            return False,f"Invalid chain at sequence {seq}",None
        previous=row.digest
        if expected == (seq,previous):
            checkpoint_ok=True
    if (head.sequence,head.digest)!=(seq,previous):
        return False,"Ledger head mismatch",None
    if not checkpoint_ok:
        return False,"External checkpoint not found",None
    return True,f"Verified {seq} entries",(seq,previous)
