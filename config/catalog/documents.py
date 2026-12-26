"""Private document access, bounded normalization and transactional audit."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from django import forms
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Sum
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_GET

from config import audit
from config.audit_format import envelope
from config.document_sanitize import MAX_INPUT, MAX_OUTPUT
from config.rbac import permitted
from config.vendor_access import active_vendor
from .models import PrivateDocument, VendorProfile

MAX_DOCUMENTS = 100
MAX_VENDOR_BYTES = 100 * 1024 * 1024
FORMATS = {".pdf": ("PDF", "application/pdf"), ".jpg": ("JPEG", "image/jpeg"),
           ".jpeg": ("JPEG", "image/jpeg"), ".png": ("PNG", "image/jpeg")}


def normalize(file):
    kind, media = FORMATS.get(Path(file.name).suffix.lower(), (None, None))
    if not kind or not 0 < file.size <= MAX_INPUT:
        raise ValidationError("Use a PDF, JPEG or PNG up to 8 MB.")
    raw = file.read(MAX_INPUT + 1)
    if not 0 < len(raw) <= MAX_INPUT:
        raise ValidationError("Use a PDF, JPEG or PNG up to 8 MB.")
    # The child gets no application secrets or database credential environment.
    env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG") if k in os.environ}
    worker = Path(__file__).resolve().parents[1] / "document_sanitize.py"
    try:
        with tempfile.TemporaryFile() as result:
            subprocess.run([sys.executable, str(worker), kind], input=raw, stdout=result,
                           stderr=subprocess.DEVNULL, env=env, timeout=30, check=True)
            result.seek(0)
            content = result.read(MAX_OUTPUT + 1)
    except (OSError, subprocess.SubprocessError):
        raise ValidationError("Document is invalid, unsupported or exceeds safe processing limits.") from None
    if not 0 < len(content) <= MAX_OUTPUT:
        raise ValidationError("Normalized document exceeds the storage limit.")
    if not content.startswith(b"%PDF-" if media == "application/pdf" else b"\xff\xd8"):
        raise ValidationError("Invalid normalized output.")
    return content, media


class UploadForm(forms.Form):
    title = forms.CharField(max_length=120)
    document = forms.FileField(widget=forms.ClearableFileInput(attrs={"accept":".pdf,.jpg,.jpeg,.png"}))
    accepted_copy = forms.BooleanField(label="I understand that only a normalized copy is retained, not the signed original.")


def access(user):
    profile = active_vendor(user)
    if profile:
        return PrivateDocument.objects.filter(vendor=profile), profile
    if permitted(user, "documents_read"):
        # Authorized internal readers may retrieve historical documents even if vendor was disabled.
        return PrivateDocument.objects.all(), None
    return None, None


def event(user, name, target, details, target_type="private_document"):
    return audit.append(envelope(name, user.pk, target_type, target, timezone.now(), details=details))


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def documents(request):
    if not request.is_secure():
        return HttpResponseForbidden("HTTPS required.")
    rows, profile = access(request.user)
    if rows is None:
        return HttpResponseForbidden()
    form = UploadForm(request.POST, request.FILES) if request.method == "POST" else UploadForm()
    if request.method == "POST":
        if not profile:
            return HttpResponseForbidden()
        if form.is_valid():
            try:
                content, media = normalize(form.cleaned_data["document"])
                with transaction.atomic():
                    # Serialize quota checks for uploads by one vendor.
                    locked = VendorProfile.objects.select_for_update().get(pk=profile.pk)
                    current = active_vendor(request.user)
                    if not current or current.pk != locked.pk:
                        return HttpResponseForbidden()
                    usage = PrivateDocument.objects.filter(vendor=locked).aggregate(count=Count("pk"), total=Sum("size"))
                    if usage["count"] >= MAX_DOCUMENTS or (usage["total"] or 0) + len(content) > MAX_VENDOR_BYTES:
                        raise ValidationError("Vendor document quota reached. Contact the administrator.")
                    row = PrivateDocument.objects.create(vendor=locked, uploaded_by=request.user,
                        title=form.cleaned_data["title"], media_type=media, size=len(content),
                        sha256=hashlib.sha256(content).hexdigest(), content=content)
                    event(request.user, "document_uploaded", row.pk, {"vendor_id":locked.pk,"media_type":media,"size":row.size,"sha256":row.sha256})
                return redirect("private_documents")
            except ValidationError as exc:
                form.add_error("document", exc)
    page = Paginator(rows.defer("content").select_related("vendor").order_by("-created", "-pk"), 30).get_page(request.GET.get("page"))
    if request.method == "GET":
        event(request.user, "document_list_viewed", profile.pk if profile else "global",
              {"page":page.number}, target_type="vendor_documents")
    return render(request,"accounts/documents.html",{"form":form,"page":page,"vendor_upload":bool(profile)},
                  status=400 if request.method=="POST" else 200)


@never_cache
@require_GET
def download(request, pk):
    if not request.is_secure():
        return HttpResponseForbidden("HTTPS required.")
    rows, _ = access(request.user)
    if rows is None:
        return HttpResponseForbidden()
    row = get_object_or_404(rows, pk=pk)
    content = bytes(row.content)
    if (len(content) != row.size or hashlib.sha256(content).hexdigest() != row.sha256
            or row.media_type not in ("application/pdf", "image/jpeg")):
        return HttpResponse("Document integrity verification failed.", status=503)
    # Audit before sending any bytes; failure prevents delivery.
    event(request.user, "document_download_authorized", row.pk,
          {"vendor_id":row.vendor_id,"media_type":row.media_type,"size":row.size,"sha256":row.sha256})
    response = HttpResponse(content, content_type=row.media_type)
    extension = "pdf" if row.media_type == "application/pdf" else "jpg"
    response["Content-Disposition"] = f'attachment; filename="document-{row.pk}.{extension}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Referrer-Policy"] = "no-referrer"
    return response
