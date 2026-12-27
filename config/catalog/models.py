from django.conf import settings
from django.db import models
from django.db.models.functions import Cast, Concat, Greatest, Length, Lower, LPad

class Master(models.Model):
    KINDS = [(x,x.title()) for x in ("category","fabric","design","colour","showroom")]
    kind = models.CharField(max_length=20, choices=KINDS)
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30, blank=True)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(Lower("name"), "kind", name="catalog_unique_name_kind"), models.UniqueConstraint(Lower("code"), "kind", condition=~models.Q(code=""), name="catalog_unique_code_kind")]
        ordering = ["kind","name"]
    def __str__(self):
        return self.name

class VendorProfile(models.Model):
    # PostgreSQL computes this from the permanent identity, including on bulk
    # and direct inserts. Pad to at least eight digits, never truncate.
    vendor_code = models.GeneratedField(
        expression=Concat(models.Value("VND-"),
            LPad(Cast("id", models.TextField()),
                 Greatest(models.Value(8), Length(Cast("id", models.TextField()))),
                 models.Value("0")), output_field=models.CharField()),
        output_field=models.CharField(max_length=23), db_persist=True, unique=True,
    )
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    business_name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=150)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    address = models.TextField()
    gstin = models.CharField(max_length=15, blank=True)
    mode = models.CharField(max_length=20, choices=[("central","Centralised"),("direct","Direct showroom"),("both","Both")], default="both")
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id__gt=0), name="vendor_positive_identity")]

    def __str__(self):
        return f"{self.vendor_code} · {self.business_name}" if self.pk and not self._state.adding else self.business_name

import uuid
from decimal import Decimal
from django.core.validators import MinValueValidator

class Product(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    vendor = models.ForeignKey(VendorProfile,on_delete=models.PROTECT)
    alternative_to = models.ForeignKey('self',null=True,blank=True,on_delete=models.PROTECT,related_name='alternatives')
    category = models.ForeignKey(Master,on_delete=models.PROTECT,related_name="+")
    fabric = models.ForeignKey(Master,on_delete=models.PROTECT,related_name="+")
    design = models.ForeignKey(Master,on_delete=models.PROTECT,related_name="+")
    colour = models.ForeignKey(Master,on_delete=models.PROTECT,related_name="+")
    photo = models.BinaryField(editable=False)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    price = models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal("0.01"))])
    lead_days = models.PositiveIntegerField()
    status = models.CharField(max_length=20,choices=[("draft","Draft"),("submitted","Submitted"),("approved","Approved"),("rejected","Rejected"),("hold","On hold"),("alternative","Alternative requested")],default="draft")
    created = models.DateTimeField(auto_now_add=True)

class Decision(models.Model):
    CHOICES = [("approved","Approve"),("rejected","Reject"),("hold","Hold"),("alternative","Request alternative")]
    product = models.ForeignKey(Product,on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    previous = models.CharField(max_length=20)
    decision = models.CharField(max_length=20,choices=CHOICES)
    remarks = models.TextField(max_length=2000)
    created = models.DateTimeField(auto_now_add=True)

class Allocation(models.Model):
    product = models.ForeignKey(Product,on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    mode = models.CharField(max_length=20,choices=[("central","Centralised"),("direct","Direct showroom")])
    quantities = models.JSONField(default=dict)
    total = models.PositiveIntegerField()
    value = models.DecimalField(max_digits=24,decimal_places=2)
    confirmed = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product"],condition=models.Q(confirmed=True),name="one_confirmed_allocation"),models.CheckConstraint(condition=models.Q(confirmed=False)|models.Q(total__gt=0),name="confirmed_allocation_positive"),models.CheckConstraint(condition=models.Q(value__gte=0),name="allocation_value_nonnegative")]

class Notification(models.Model):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    product = models.ForeignKey(Product,null=True,blank=True,on_delete=models.PROTECT)
    message = models.CharField(max_length=300)
    read = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

class LoginThrottle(models.Model):
    key = models.CharField(max_length=64,primary_key=True)
    count = models.PositiveIntegerField(default=0)
    expires = models.DateTimeField(db_index=True)
    blocked_logged = models.BooleanField(default=False)

class AuditEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+")
    target = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+")
    action = models.CharField(max_length=40)
    created = models.DateTimeField(auto_now_add=True)

class Department(models.Model):
    name=models.CharField(max_length=150,unique=True)
    active=models.BooleanField(default=True)
    def __str__(self):
        return self.name

class OrganizationalScope(models.Model):
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    unrestricted=models.BooleanField(default=False)
    showrooms=models.ManyToManyField(Master,blank=True)
    departments=models.ManyToManyField(Department,blank=True)

class MFAState(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    totp_secret = models.TextField(blank=True)  # encrypted, never displayed after enrollment
    last_totp_step = models.BigIntegerField(default=-1)
    version = models.PositiveIntegerField(default=0)
    force_enrollment = models.BooleanField(default=False)
    failures = models.PositiveIntegerField(default=0)
    retry_after = models.DateTimeField(null=True, blank=True)

class MFAPasskey(models.Model):
    state = models.ForeignKey(MFAState, on_delete=models.CASCADE, related_name="passkeys")
    credential_hash = models.CharField(max_length=64, unique=True)
    credential_id = models.BinaryField()
    public_key = models.BinaryField()
    sign_count = models.PositiveBigIntegerField(default=0)
    label = models.CharField(max_length=80)
    created = models.DateTimeField(auto_now_add=True)

class MFARecoveryCode(models.Model):
    state = models.ForeignKey(MFAState, on_delete=models.CASCADE, related_name="recovery_codes")
    digest = models.CharField(max_length=64)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["state", "digest"], name="mfa_unique_recovery_digest")]

class MFARolePolicy(models.Model):
    group = models.OneToOneField("auth.Group", on_delete=models.CASCADE)
    required = models.BooleanField(default=True)

class MFATicket(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    state = models.ForeignKey(MFAState, on_delete=models.CASCADE)
    session_key_digest = models.CharField(max_length=64)
    auth_hash = models.CharField(max_length=128)
    version = models.PositiveIntegerField()
    expires = models.DateTimeField(db_index=True)
    used = models.BooleanField(default=False)
    challenge = models.BinaryField(null=True)
    challenge_kind = models.CharField(max_length=16, blank=True)
    pending_totp = models.TextField(blank=True)

class PasswordHistory(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    encoded = models.CharField(max_length=128)
    created = models.DateTimeField(auto_now_add=True)

class LoginSecurityEvent(models.Model):
    kind = models.CharField(max_length=24, choices=[(x, x.replace("_", " ").title()) for x in (
        "password_rejected", "password_verified", "account_throttled", "ip_throttled")])
    account_key = models.CharField(max_length=64)
    client_key = models.CharField(max_length=64)
    created = models.DateTimeField(auto_now_add=True, db_index=True)

class AuditHead(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    sequence = models.PositiveBigIntegerField(default=0)
    digest = models.CharField(max_length=64, default="0" * 64)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name="audit_head_singleton")]


class AuditLedger(models.Model):
    sequence = models.PositiveBigIntegerField(primary_key=True)
    previous = models.CharField(max_length=64)
    digest = models.CharField(max_length=64)
    payload = models.JSONField()


class APICredential(models.Model):
    """A service credential bound to an existing internal authorization principal."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    label = models.CharField(max_length=80)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="api_credentials")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_api_credentials")
    secret_digest = models.CharField(max_length=64, editable=False)
    scopes = models.JSONField(default=list)
    created = models.DateTimeField(auto_now_add=True)
    expires = models.DateTimeField(db_index=True)
    revoked = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="revoked_api_credentials")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(expires__gt=models.F("created")), name="api_credential_positive_lifetime"),
            models.CheckConstraint(condition=(models.Q(revoked__isnull=True, revoked_by__isnull=True) |
                models.Q(revoked__isnull=False, revoked_by__isnull=False)), name="api_credential_revocation_pair"),
        ]


class PrivateDocument(models.Model):
    """A passive, normalized copy, never a publicly served media file."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vendor = models.ForeignKey(VendorProfile, on_delete=models.PROTECT, related_name="private_documents")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=120)
    media_type = models.CharField(max_length=32, choices=[("application/pdf", "PDF"), ("image/jpeg", "JPEG")])
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64, editable=False)
    content = models.BinaryField(editable=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(size__gt=0, size__lte=12*1024*1024), name="private_document_size_limit"),
                       models.CheckConstraint(condition=models.Q(media_type__in=["application/pdf", "image/jpeg"]), name="private_document_media_type")]
        indexes = [models.Index(fields=["vendor", "-created"], name="private_doc_vendor_created")]


class SecurityIncident(models.Model):
    SEVERITIES = [(x, x.title()) for x in ("critical", "high", "medium", "low")]
    STATES = [(x, x.title()) for x in ("reported", "investigating", "contained", "recovered", "closed")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=120)
    summary = models.TextField(max_length=2000)
    severity = models.CharField(max_length=12, choices=SEVERITIES)
    state = models.CharField(max_length=16, choices=STATES, default="reported")
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reported_incidents")
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assigned_incidents")
    created = models.DateTimeField(auto_now_add=True)
    response_due = models.DateTimeField(db_index=True)
    acknowledged = models.DateTimeField(null=True, blank=True)
    escalation_count = models.PositiveIntegerField(default=0)
    version = models.PositiveIntegerField(default=0)

    @property
    def response_late(self):
        from django.utils import timezone
        return (self.acknowledged or timezone.now()) > self.response_due

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(severity__in=["critical","high","medium","low"]), name="incident_valid_severity"),
            models.CheckConstraint(condition=models.Q(state__in=["reported","investigating","contained","recovered","closed"]), name="incident_valid_state"),
        ]


class IncidentEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    incident = models.ForeignKey(SecurityIncident, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=32)
    note = models.TextField(max_length=2000)
    details = models.JSONField(default=dict)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["incident","-created"], name="incident_event_created")]


class ApprovalRequest(models.Model):
    OPERATIONS = [("role_permissions","Role permissions"),("role_assignment","Role assignment"),("scope","Organizational scope")]
    STATES = [("pending","Pending"),("executed","Approved and executed"),("rejected","Rejected"),("cancelled","Cancelled")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operation = models.CharField(max_length=24, choices=OPERATIONS)
    proposal = models.JSONField()
    before = models.JSONField()
    maker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="made_approvals")
    checker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assigned_approvals")
    created = models.DateTimeField(auto_now_add=True)
    expires = models.DateTimeField()
    status = models.CharField(max_length=12, choices=STATES, default="pending")
    decided = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="decided_approvals")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(maker=models.F("checker")),name="approval_independent_checker"),
            models.CheckConstraint(condition=models.Q(operation__in=["role_permissions","role_assignment","scope"]),name="approval_valid_operation"),
            models.CheckConstraint(condition=models.Q(expires__gt=models.F("created")),name="approval_positive_lifetime"),
            models.CheckConstraint(condition=(
                models.Q(status="pending",decided__isnull=True,decided_by__isnull=True)
                | models.Q(status__in=["executed","rejected"],decided__isnull=False,decided_by__isnull=False,decided_by=models.F("checker"))
                | models.Q(status="cancelled",decided__isnull=False,decided_by__isnull=False,decided_by=models.F("maker"))),name="approval_decision_actor"),
        ]
        indexes = [models.Index(fields=["status","-created"],name="approval_status_created")]


class ApprovalEvent(models.Model):
    approval = models.ForeignKey(ApprovalRequest, on_delete=models.PROTECT, related_name="history")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=16)
    reason = models.TextField(max_length=1000)
    created = models.DateTimeField(auto_now_add=True)


class SessionControl(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    reject_legacy = models.BooleanField(default=False)


class PortalSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="portal_sessions")
    key_digest = models.CharField(max_length=64, unique=True, editable=False)
    auth_digest = models.CharField(max_length=64, editable=False)
    mfa_version = models.PositiveIntegerField(default=0)
    browser = models.CharField(max_length=24)
    device = models.CharField(max_length=24)
    started = models.DateTimeField()
    last_seen = models.DateTimeField()
    expires = models.DateTimeField(db_index=True)
    revoked = models.DateTimeField(null=True, blank=True)
    ended_reason = models.CharField(max_length=32, blank=True)
    class Meta:
        indexes = [models.Index(fields=["user","revoked","-last_seen"], name="portal_session_user_active")]
