"""Restricted incident case register and append-only evidence/action timeline."""
from datetime import datetime, timedelta

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden, HttpResponseBadRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from config import audit
from config.audit_format import envelope
from config.rbac import permitted
from .models import SecurityIncident, IncidentEvent

TRANSITIONS = {"reported": ("investigating",), "investigating": ("contained", "closed"),
               "contained": ("recovered",), "recovered": ("closed", "investigating"),
               "closed": ("investigating",)}


def can_read(user):
    return permitted(user, "incidents_read") and not user.groups.filter(name="Vendor").exists()


def can_manage(user):
    return can_read(user) and permitted(user, "incidents_manage") and not user.groups.filter(name="Password change required").exists()


def officers():
    # No automatic access grant from assignment; an officer must already hold both capabilities.
    users = get_user_model().objects.filter(is_active=True).filter(Q(is_superuser=True)|Q(organizationalscope__unrestricted=True)).exclude(groups__name__in=["Vendor","Password change required"])
    return users.filter(pk__in=[user.pk for user in users if can_manage(user)]).order_by("username")


def target_minutes(severity):
    return settings.PORTAL_INCIDENT_RESPONSE_MINUTES[severity]


def record(incident, actor, kind, note, details=None, audit_details=None):
    row = IncidentEvent.objects.create(incident=incident, actor=actor, kind=kind, note=note, details=details or {})
    # Sensitive narrative, deadlines' legal basis and evidence locators remain in the restricted case.
    safe = {"version":incident.version,"severity":incident.severity,"state":incident.state,
            "assignee_id":incident.assignee_id, **(audit_details or {})}
    audit.append(envelope("incident_"+kind, actor.pk, "security_incident", incident.pk, row.created,
                          details=safe, source={"table":"incident_event","id":str(row.pk)}))
    return row


class CreateForm(forms.Form):
    title = forms.CharField(max_length=120)
    summary = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows":3}))
    severity = forms.ChoiceField(choices=SecurityIncident.SEVERITIES)
    assignee = forms.ModelChoiceField(queryset=get_user_model().objects.none())

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["assignee"].queryset = officers()


class ActionForm(forms.Form):
    version = forms.IntegerField(min_value=0, widget=forms.HiddenInput)
    note = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows":2}))

    def __init__(self, operation, incident, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["version"].initial = incident.version
        if operation in ("assign","escalate"):
            self.fields["assignee"] = forms.ModelChoiceField(queryset=officers())
        elif operation == "severity":
            self.fields["severity"] = forms.ChoiceField(choices=SecurityIncident.SEVERITIES)
        elif operation == "transition":
            self.fields["state"] = forms.ChoiceField(choices=[(x,x.title()) for x in TRANSITIONS[incident.state]])
        elif operation == "evidence":
            self.fields["reference"] = forms.CharField(max_length=300, label="Restricted evidence reference (not a file or link)")
            self.fields["custodian"] = forms.CharField(max_length=120, label="Evidence custodian")
            self.fields["digest"] = forms.RegexField(regex=r"^[a-fA-F0-9]{64}$", required=False, label="SHA-256 if available")
        elif operation == "custody":
            self.fields["evidence"] = forms.ModelChoiceField(queryset=incident.events.filter(kind="evidence"), label="Evidence record")
            self.fields["evidence"].label_from_instance = lambda event: str(event.pk)+" · "+event.created.isoformat()
            self.fields["custodian"] = forms.CharField(max_length=120, label="New custodian")
        elif operation == "deadline":
            self.fields["basis"] = forms.CharField(max_length=300, label="Authority / reviewed deadline basis")
            self.fields["due"] = forms.DateTimeField(widget=forms.DateTimeInput(attrs={"type":"datetime-local"}), label="External reporting deadline (IST)")
        elif operation == "deadline_complete":
            completed = incident.events.filter(kind="deadline_complete").values_list("details__deadline_id",flat=True)
            self.fields["deadline"] = forms.ModelChoiceField(
                queryset=incident.events.filter(kind="deadline").exclude(pk__in=[x for x in completed if x]),
                label="External deadline")
            self.fields["deadline"].label_from_instance = lambda event: str(event.pk)+" · "+event.details["due"]


OPERATIONS = {"assign":"Assign responsible officer","escalate":"Record escalation and assign officer",
              "severity":"Reassess severity","transition":"Change incident state","evidence":"Record evidence",
              "custody":"Record evidence custody transfer","deadline":"Record reviewed external deadline",
              "deadline_complete":"Record external deadline completion"}


def allowed_operations(user, incident):
    if not can_manage(user):
        return {}
    return {op:label for op,label in OPERATIONS.items()
            if op != "transition" or user.is_superuser or user.pk == incident.assignee_id}


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def register(request):
    if not request.is_secure() or not can_read(request.user):
        return HttpResponseForbidden()
    manage = can_manage(request.user)
    form = CreateForm(request.POST if request.method=="POST" else None) if manage else None
    if request.method=="POST":
        if not manage:
            return HttpResponseForbidden()
        if form.is_valid():
            with transaction.atomic():
                data = form.cleaned_data
                if not can_manage(data["assignee"]):
                    return HttpResponseForbidden("Officer is not eligible.")
                minutes = target_minutes(data["severity"])
                incident = SecurityIncident.objects.create(**data, reported_by=request.user,
                    response_due=timezone.now()+timedelta(minutes=minutes))
                record(incident,request.user,"reported","Incident registered.",
                       {"response_due":incident.response_due.isoformat(),"target_minutes":minutes},
                       {"response_due":incident.response_due.isoformat()})
            return redirect("incident_detail",pk=incident.pk)
    rows = SecurityIncident.objects.select_related("assignee").order_by("-created","-pk")
    page = Paginator(rows,30).get_page(request.GET.get("page"))
    return render(request,"accounts/incidents.html",{"form":form,"page":page},
                  status=400 if request.method=="POST" else 200)


def apply(incident, actor, operation, data):
    """Called with the incident row locked; all writes including audit are atomic."""
    note = data["note"]
    details = {}
    safe = {}
    if operation in ("assign","escalate"):
        assignee = data["assignee"]
        if not can_manage(assignee):
            return HttpResponseForbidden("Officer is not eligible.")
        details = safe = {"previous_assignee_id":incident.assignee_id,"new_assignee_id":assignee.pk}
        incident.assignee = assignee
        if operation=="escalate":
            incident.escalation_count += 1
    elif operation=="severity":
        previous = incident.severity
        incident.severity = data["severity"]
        # Reassessment cannot extend an existing response target.
        incident.response_due = min(incident.response_due, incident.created+timedelta(minutes=target_minutes(incident.severity)))
        details = safe = {"previous_severity":previous,"response_due":incident.response_due.isoformat()}
    elif operation=="transition":
        previous = incident.state
        incident.state = data["state"]
        if incident.state not in TRANSITIONS[previous]:
            return HttpResponseBadRequest("Invalid state transition.")
        if incident.acknowledged is None and incident.state=="investigating":
            incident.acknowledged = timezone.now()
        details = safe = {"previous_state":previous,"new_state":incident.state}
    elif operation=="evidence":
        details = {"reference":data["reference"],"custodian":data["custodian"],"digest":data["digest"].lower()}
    elif operation=="custody":
        details = {"evidence_id":str(data["evidence"].pk),"custodian":data["custodian"]}
        safe = {"evidence_id":str(data["evidence"].pk)}
    elif operation=="deadline":
        details = {"basis":data["basis"],"due":data["due"].isoformat()}
    elif operation=="deadline_complete":
        details = {"deadline_id":str(data["deadline"].pk),"completed":timezone.now().isoformat()}
        safe = {"deadline_id":str(data["deadline"].pk)}
    incident.version += 1
    incident.save(update_fields=["assignee","severity","response_due","state","acknowledged","escalation_count","version"])
    record(incident,actor,operation,note,details,safe)
    return redirect("incident_detail",pk=incident.pk)


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def detail(request, pk):
    if not request.is_secure() or not can_read(request.user):
        return HttpResponseForbidden()
    failed = None
    operation = request.POST.get("operation") if request.method=="POST" else None
    if request.method=="POST":
        with transaction.atomic():
            incident = get_object_or_404(SecurityIncident.objects.select_for_update(),pk=pk)
            if operation not in allowed_operations(request.user,incident):
                return HttpResponseForbidden()
            # Check stale version before form validation, including stale state choices.
            if str(incident.version) != request.POST.get("version"):
                return HttpResponse("Case changed; reload before submitting.",status=409)
            failed = ActionForm(operation,incident,request.POST)
            if failed.is_valid():
                return apply(incident,request.user,operation,failed.cleaned_data)
    else:
        incident = get_object_or_404(SecurityIncident.objects.select_related("assignee","reported_by"),pk=pk)
    # Only expose narrative in the incident-specific authorized view, not the central audit.
    forms_list = [(op,label,failed if op==operation and failed is not None else ActionForm(op,incident))
                  for op,label in allowed_operations(request.user,incident).items()]
    event_page = Paginator(incident.events.select_related("actor").order_by("-created","-pk"),50).get_page(request.GET.get("page"))
    completed = set(incident.events.filter(kind="deadline_complete").values_list("details__deadline_id",flat=True))
    deadlines = [{"event":row,"complete":str(row.pk) in completed,
                  "overdue":str(row.pk) not in completed and timezone.now() > datetime.fromisoformat(row.details["due"])}
                 for row in incident.events.filter(kind="deadline").order_by("created")]
    return render(request,"accounts/incident_detail.html",{"incident":incident,"actions":forms_list,"events":event_page,
                                                           "deadlines":deadlines},status=400 if failed is not None else 200)
