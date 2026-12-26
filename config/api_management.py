"""Superuser-only, CSRF-protected credential lifecycle interface."""
from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.http import HttpResponseForbidden, HttpResponseBadRequest
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_protect

from config import api_credentials
from config.catalog.models import APICredential
from config.password_security import authorize_admin_reset


class IssueForm(forms.Form):
    label = forms.CharField(max_length=80)
    owner = forms.ModelChoiceField(queryset=get_user_model().objects.none())
    scopes = forms.MultipleChoiceField(choices=list(api_credentials.SCOPES.items()), widget=forms.CheckboxSelectMultiple)
    days = forms.IntegerField(min_value=1, max_value=api_credentials.MAX_DAYS, initial=30)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        candidates = get_user_model().objects.filter(is_active=True, is_superuser=False, is_staff=False)
        self.fields["owner"].queryset = candidates.filter(pk__in=[u.pk for u in candidates if api_credentials.eligible(u)])


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def credentials(request):
    if not request.is_secure() or not api_credentials._manager(request.user):
        return HttpResponseForbidden()
    form = IssueForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        with transaction.atomic():
            # Reuse the existing HTTPS + recent MFA + password + confirmation gate.
            if not authorize_admin_reset(request):
                return HttpResponseForbidden("Sign in with MFA again and confirm your password.")
            operation = request.POST.get("operation")
            if operation == "revoke":
                pk = request.POST.get("credential")
                import uuid
                try:
                    pk = uuid.UUID(pk or "")
                except ValueError:
                    return HttpResponseBadRequest("Invalid credential.")
                row = get_object_or_404(APICredential, pk=pk)
                api_credentials.revoke(request.user, row.pk)
                return redirect("api_credentials")
            if operation != "issue":
                return HttpResponseBadRequest("Invalid operation.")
            if form.is_valid():
                try:
                    row, token = api_credentials.issue(request.user, **form.cleaned_data)
                except ValidationError as exc:
                    form.add_error(None, exc)
                else:
                    return render(request, "accounts/api_issued.html", {"credential_id": row.pk, "token": token}, status=201)
    rows = APICredential.objects.select_related("owner", "created_by").order_by("-created")
    page = Paginator(rows, 30).get_page(request.GET.get("page"))
    return render(request, "accounts/api_credentials.html", {"form": form, "page": page})
