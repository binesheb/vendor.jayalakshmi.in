"""Restricted approval queue with recent MFA/password confirmation."""
from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render,redirect,get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from config import approvals
from config.catalog.models import ApprovalRequest
from config.password_security import authorize_admin_reset


class MakerForm(forms.Form):
    checker=forms.ModelChoiceField(queryset=get_user_model().objects.none())
    reason=forms.CharField(max_length=1000,widget=forms.Textarea(attrs={"rows":2}))

    def __init__(self, actor, *args, **kwargs):
        super().__init__(*args,**kwargs)
        self.fields["checker"].queryset=get_user_model().objects.filter(is_active=True,is_superuser=True).exclude(pk=actor.pk).exclude(groups__name__in=["Vendor","Password change required"])


class DecisionForm(forms.Form):
    decision=forms.ChoiceField(choices=[("approve","Approve and execute"),("reject","Reject"),("cancel","Cancel")])
    reason=forms.CharField(max_length=1000,widget=forms.Textarea(attrs={"rows":2}))


def request_change(request,operation,proposal):
    form=MakerForm(request.user,request.POST)
    if not form.is_valid():
        return HttpResponse("An independent checker and reason are required.",status=400)
    if not authorize_admin_reset(request):
        return HttpResponseForbidden("Recent MFA, administrator password and confirmation required.")
    try:
        row=approvals.submit(request.user,form.cleaned_data["checker"],operation,proposal,form.cleaned_data["reason"])
    except ValidationError as exc:
        return HttpResponse("Change request rejected: "+"; ".join(exc.messages),status=400)
    return redirect("approval_detail",pk=row.pk)


@never_cache
@csrf_protect
@require_http_methods(["GET"])
def queue(request):
    if not request.is_secure() or not approvals.administrator(request.user):
        return HttpResponseForbidden()
    rows=ApprovalRequest.objects.select_related("maker","checker").order_by("-created")
    return render(request,"accounts/approvals.html",{"page":Paginator(rows,30).get_page(request.GET.get("page"))})


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def detail(request,pk):
    if not request.is_secure() or not approvals.administrator(request.user):
        return HttpResponseForbidden()
    row=get_object_or_404(ApprovalRequest.objects.select_related("maker","checker"),pk=pk)
    form=DecisionForm(request.POST if request.method=="POST" else None)
    if row.status=="pending":
        choices = [("approve","Approve and execute"),("reject","Reject")] if request.user.pk==row.checker_id else ([("cancel","Cancel")] if request.user.pk==row.maker_id else [])
    else:
        choices=[]
    form.fields["decision"].choices=choices
    if request.method=="POST":
        if not choices or request.POST.get("decision") not in dict(choices):
            return HttpResponseForbidden()
        if form.is_valid():
            if not authorize_admin_reset(request):
                return HttpResponseForbidden("Recent MFA, administrator password and confirmation required.")
            try:
                approvals.decide(request.user,row.pk,**form.cleaned_data)
            except PermissionError:
                return HttpResponseForbidden()
            except approvals.Conflict as exc:
                return HttpResponse("; ".join(exc.messages),status=409)
            except ValidationError as exc:
                return HttpResponse("; ".join(exc.messages),status=400)
            return redirect("approval_detail",pk=row.pk)
    return render(request,"accounts/approval_detail.html",{"approval":row,"form":form if choices else None,
        "history":row.history.select_related("actor").order_by("created","pk")},status=400 if request.method=="POST" else 200)
