"""Maker-checker protection for registered RBAC and organizational scope writes."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from config import audit
from config.audit_format import envelope
from config.catalog.models import ApprovalRequest, ApprovalEvent, OrganizationalScope, Master, Department
from config.rbac import CAPABILITIES


class Conflict(ValidationError):
    pass


def administrator(user):
    return (user.is_authenticated and user.is_active and user.is_superuser
            and not user.groups.filter(name__in=["Vendor","Password change required"]).exists())


def _serialize():
    # One namespace lock for these low-volume administrative changes, including new role names.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [719019])


def _user(pk):
    user = get_user_model().objects.select_for_update().filter(pk=pk,is_staff=False,is_superuser=False).first()
    if not user or user.groups.filter(name="Vendor").exists():
        raise Conflict("Target is no longer an eligible internal account.")
    return user


def _permissions(codes):
    if not isinstance(codes,list) or codes != sorted(set(codes)):
        raise ValidationError("Invalid permissions.")
    rows = Permission.objects.filter(content_type__app_label="catalog",content_type__model="product",
        codename__in=codes).order_by("codename")
    if any(c not in ("portal_"+cap for cap in CAPABILITIES) for c in codes) or list(rows.values_list("codename",flat=True)) != codes:
        raise Conflict("Permission definitions changed.")
    return rows


def _permission_snapshot(group):
    return list(group.permissions.order_by("pk").values("id","codename"))


def _scope_snapshot(user):
    scope=OrganizationalScope.objects.filter(user=user).first()
    return {"scope_id":scope.pk if scope else None,"unrestricted":scope.unrestricted if scope else False,
            "showrooms":list(scope.showrooms.order_by("pk").values("id","name")) if scope else [],
            "departments":list(scope.departments.order_by("pk").values("id","name")) if scope else []}


def _role_snapshot(user):
    return {"groups":[{"id":g.pk,"name":g.name,"permissions":_permission_snapshot(g)}
                      for g in user.groups.order_by("pk")],
            "direct_permissions":list(user.user_permissions.order_by("pk").values("id","codename"))}


def _choices(model, requested, **filters):
    if not isinstance(requested,list):
        raise ValidationError("Invalid selections.")
    rows = model.objects.filter(pk__in=[x["id"] for x in requested],**filters).order_by("pk")
    if list(rows.values("id","name")) != requested:
        raise Conflict("Selected organization records changed or are no longer active.")
    return rows


def _inspect(operation, proposal):
    """Revalidate payload under shared transaction lock; return exact snapshot and targets."""
    if operation == "role_permissions":
        name = proposal["name"]
        if not isinstance(name,str) or not name.startswith("Portal: ") or not 8 < len(name) <= 150:
            raise ValidationError("Invalid role name.")
        permissions = _permissions(proposal["permissions"])
        group = Group.objects.select_for_update().filter(name=name).first()
        before = {"group_id":group.pk if group else None,
                  "permissions":_permission_snapshot(group) if group else [],
                  "member_ids":list(group.user_set.order_by("pk").values_list("pk",flat=True)) if group else []}
        return before,(group,permissions)
    if operation == "role_assignment":
        user = _user(proposal["user_id"])
        group = Group.objects.select_for_update().filter(pk=proposal["group_id"],name__startswith="Portal: ").first()
        if not group or proposal["action"] not in ("grant","revoke"):
            raise Conflict("Role or action is no longer valid.")
        if proposal["action"]=="grant" and not user.is_active:
            raise Conflict("Cannot grant access to an inactive account.")
        before = {"username":user.username,"active":user.is_active,"group_name":group.name,
                  "permissions":_permission_snapshot(group),"member":user.groups.filter(pk=group.pk).exists(),
                  "target_scope":_scope_snapshot(user),"target_roles":_role_snapshot(user)}
        return before,(user,group)
    if operation == "scope":
        user = _user(proposal["user_id"])
        shops = _choices(Master,proposal["showrooms"],kind="showroom",active=True)
        departments = _choices(Department,proposal["departments"],active=True)
        if type(proposal["unrestricted"]) is not bool:
            raise ValidationError("Invalid scope.")
        scope = OrganizationalScope.objects.select_for_update().filter(user=user).first()
        before = {"username":user.username,"active":user.is_active,"target_roles":_role_snapshot(user),"scope_id":scope.pk if scope else None,
            "unrestricted":scope.unrestricted if scope else False,
            "showrooms":list(scope.showrooms.order_by("pk").values("id","name")) if scope else [],
            "departments":list(scope.departments.order_by("pk").values("id","name")) if scope else []}
        return before,(user,scope,shops,departments)
    raise ValidationError("Unsupported protected operation.")


def _event(row,actor,action,reason):
    event=ApprovalEvent.objects.create(approval=row,actor=actor,action=action,reason=reason)
    audit.append(envelope("approval_"+action,actor.pk,"approval_request",row.pk,event.created,
        details={"operation":row.operation,"maker_id":row.maker_id,"checker_id":row.checker_id,"status":row.status},
        source={"table":"approval_event","id":event.pk}))


@transaction.atomic
def submit(actor,checker,operation,proposal,reason):
    if not administrator(actor) or not administrator(checker) or actor.pk==checker.pk:
        raise ValidationError("A different active superuser must be assigned as checker.")
    if not isinstance(reason,str) or not reason.strip() or len(reason)>1000:
        raise ValidationError("A reason is required.")
    _serialize()
    before,_ = _inspect(operation,proposal)
    row=ApprovalRequest.objects.create(operation=operation,proposal=proposal,before=before,
        maker=actor,checker=checker,expires=timezone.now()+timedelta(hours=24))
    _event(row,actor,"submitted",reason)
    return row


def _apply(row,targets,actor):
    data=row.proposal
    if row.operation=="role_permissions":
        group,permissions=targets
        if group is None:
            group=Group.objects.create(name=data["name"])
        group.permissions.set(permissions)
        audit.account(actor,actor,"role_permissions_changed")
    elif row.operation=="role_assignment":
        user,group=targets
        if data["action"]=="grant":
            user.groups.add(group)
        else:
            user.groups.remove(group)
        audit.account(actor,user,"role_assignment_changed")
    elif row.operation=="scope":
        user,scope,shops,departments=targets
        if scope is None:
            scope=OrganizationalScope.objects.create(user=user,unrestricted=data["unrestricted"])
        else:
            scope.unrestricted=data["unrestricted"]
            scope.save(update_fields=["unrestricted"])
        scope.showrooms.set(shops)
        scope.departments.set(departments)
        audit.account(actor,user,"organizational_scope_changed")
    else:
        raise ValidationError("Unsupported operation.")


@transaction.atomic
def decide(actor,pk,decision,reason):
    if not administrator(actor):
        raise PermissionError("Administrator access required.")
    if decision not in ("approve","reject","cancel") or not isinstance(reason,str) or not reason.strip() or len(reason)>1000:
        raise ValidationError("Invalid decision or reason.")
    _serialize()
    row=ApprovalRequest.objects.select_for_update().select_related("maker","checker").get(pk=pk)
    expected = row.maker_id if decision=="cancel" else row.checker_id
    if actor.pk!=expected or (decision!="cancel" and actor.pk==row.maker_id):
        raise PermissionError("Only the assigned independent checker or the maker for cancellation may act.")
    if row.status!="pending":
        raise Conflict("This request has already been decided.")
    if decision=="approve":
        if row.expires<=timezone.now() or not administrator(row.maker) or not administrator(row.checker):
            raise Conflict("Request expired or an administrator is no longer eligible.")
        before,targets = _inspect(row.operation,row.proposal)
        if before!=row.before:
            raise Conflict("Protected data changed; cancel and submit a fresh request.")
        _apply(row,targets,actor)
    row.status={"approve":"executed","reject":"rejected","cancel":"cancelled"}[decision]
    row.decided=timezone.now()
    row.decided_by=actor
    row.save(update_fields=["status","decided","decided_by"])
    _event(row,actor,row.status,reason)
    return row
