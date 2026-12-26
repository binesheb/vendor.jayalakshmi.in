"""Private document regressions, synthetic payloads only."""
import io
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, connection, transaction
from django.test import Client, TestCase
from django.urls import reverse
from PIL import Image
import pypdfium2

from config import audit
from config.catalog import documents
from config.catalog.models import AuditLedger, OrganizationalScope, PrivateDocument, VendorProfile
from config.test_mfa import force_mfa_login


def image_file(name="sample.png", format="PNG", size=(30, 30), extra=b""):
    stream = io.BytesIO()
    Image.new("RGB", size, "white").save(stream, format=format)
    return SimpleUploadedFile(name, stream.getvalue()+extra, content_type="application/octet-stream")


class PrivateDocumentTests(TestCase):
    def setUp(self):
        self.url=reverse("private_documents")
        self.profiles=[]
        User=get_user_model()
        group=Group.objects.get_or_create(name="Vendor")[0]
        for name in ("document-a","document-b"):
            user=User.objects.create_user(name)
            user.groups.add(group)
            self.profiles.append(VendorProfile.objects.create(user=user,business_name=name,
                contact_person=name,phone="123",address="Test"))
        self.client.force_login(self.profiles[0].user)

    def upload(self, file=None, **overrides):
        data={"title":"Synthetic confidential title","document":file or image_file(),"accepted_copy":"on"}
        data.update(overrides)
        return self.client.post(self.url,data,secure=True)

    def download_url(self,row):
        return reverse("private_document_download",args=[row.pk])

    def test_image_normalization_and_private_download_audit(self):
        marker=b"<script>synthetic-trailing-marker</script>"
        self.assertEqual(self.upload(image_file(extra=marker)).status_code,302)
        row=PrivateDocument.objects.get()
        self.assertEqual(row.vendor,self.profiles[0])
        self.assertEqual(row.media_type,"image/jpeg")
        self.assertNotIn(marker,bytes(row.content))
        self.assertContains(self.client.get(self.url,secure=True),row.title)
        r=self.client.get(self.download_url(row),secure=True)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.content,bytes(row.content))
        self.assertIn("attachment",r["Content-Disposition"])
        self.assertIn("no-store",r["Cache-Control"])
        self.assertEqual(r["X-Content-Type-Options"],"nosniff")
        self.assertNotIn(row.title,r["Content-Disposition"])
        self.assertNotIn(row.title,str(list(AuditLedger.objects.values_list("payload",flat=True))))
        for name in ("document_uploaded","document_list_viewed","document_download_authorized"):
            self.assertEqual(AuditLedger.objects.filter(payload__event=name).count(),1)
        self.assertTrue(audit.verify()[0])

    def test_pdf_is_rendered_to_new_passive_copy(self):
        raw=io.BytesIO()
        Image.new("RGB",(100,100),"white").save(raw,format="PDF",title="Synthetic original metadata")
        original=raw.getvalue()
        response=self.upload(SimpleUploadedFile("test.pdf",original,content_type="application/pdf"))
        self.assertEqual(response.status_code,302,response.content[:2000])
        row=PrivateDocument.objects.get()
        self.assertEqual(row.media_type,"application/pdf")
        result=bytes(row.content)
        self.assertNotEqual(original,result)
        self.assertNotIn(b"Synthetic original metadata",result)
        doc=pypdfium2.PdfDocument(result)
        try:
            self.assertEqual(len(doc),1)
        finally:
            doc.close()
        self.assertEqual(self.client.get(self.download_url(row),secure=True).status_code,200)

    def test_wrong_types_malformed_oversize_and_consent(self):
        for file in (SimpleUploadedFile("bad.svg",b"<svg/>"),SimpleUploadedFile("bad.pdf",b"%PDF-1.7\ninvalid"),
                     image_file("bad.pdf"),SimpleUploadedFile("bad.png",b"not an image"),
                     image_file("bad.jpg",format="PNG"),SimpleUploadedFile("big.pdf",b"x"*(documents.MAX_INPUT+1))):
            self.assertEqual(self.upload(file).status_code,400)
        self.assertEqual(self.upload(accepted_copy="").status_code,400)
        self.assertFalse(PrivateDocument.objects.exists())
        self.assertFalse(AuditLedger.objects.filter(payload__event="document_uploaded").exists())

    def test_pdf_page_budget_and_processing_timeout(self):
        raw=io.BytesIO()
        pages=[Image.new("RGB",(20,20),"white") for _ in range(13)]
        pages[0].save(raw,format="PDF",save_all=True,append_images=pages[1:])
        self.assertEqual(self.upload(SimpleUploadedFile("many.pdf",raw.getvalue())).status_code,400)
        import subprocess
        with patch("config.catalog.documents.subprocess.run",side_effect=subprocess.TimeoutExpired("worker",30)):
            self.assertEqual(self.upload().status_code,400)
        self.assertFalse(PrivateDocument.objects.exists())

    def test_cross_vendor_and_anonymous_boundaries(self):
        self.assertEqual(self.upload(vendor=self.profiles[1].pk,uploaded_by=self.profiles[1].user_id).status_code,302)
        row=PrivateDocument.objects.get()
        self.assertEqual(row.vendor,self.profiles[0])
        self.client.force_login(self.profiles[1].user)
        self.assertNotContains(self.client.get(self.url,secure=True),row.title)
        self.assertEqual(self.client.get(self.download_url(row),secure=True).status_code,404)
        self.assertEqual(Client().get(self.download_url(row),secure=True).status_code,403)
        self.assertEqual(Client().post(self.url,{},secure=True).status_code,403)
        self.assertFalse(AuditLedger.objects.filter(payload__event="document_download_authorized").exists())

    def test_inactive_vendor_and_https(self):
        self.assertEqual(self.upload().status_code,302)
        row=PrivateDocument.objects.get()
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.assertEqual(self.client.get(self.download_url(row)).status_code,403)
        self.profiles[0].active=False
        self.profiles[0].save()
        self.assertEqual(self.client.get(self.url,secure=True).status_code,403)
        self.assertEqual(self.client.get(self.download_url(row),secure=True).status_code,403)

    def test_explicit_internal_permission_and_revocation(self):
        self.assertEqual(self.upload().status_code,302)
        row=PrivateDocument.objects.get()
        user=get_user_model().objects.create_user("doc-reader")
        role=Group.objects.create(name="Portal: Document readers")
        user.groups.add(role)
        scope=OrganizationalScope.objects.create(user=user,unrestricted=True)
        self.client.force_login(user)
        self.assertEqual(self.client.get(self.download_url(row),secure=True).status_code,403)
        perm=Permission.objects.get(content_type__app_label="catalog",codename="portal_documents_read")
        role.permissions.add(perm)
        self.assertContains(self.client.get(self.url,secure=True),row.title)
        self.assertEqual(self.client.get(self.download_url(row),secure=True).status_code,200)
        self.assertEqual(self.upload().status_code,403)
        scope.unrestricted=False
        scope.save()
        self.assertEqual(self.client.get(self.download_url(row),secure=True).status_code,403)
        scope.unrestricted=True
        scope.save()
        role.permissions.remove(perm)
        self.assertEqual(self.client.get(self.download_url(row),secure=True).status_code,403)
        admin=get_user_model().objects.create_superuser("doc-admin")
        force_mfa_login(self.client,admin)
        self.assertEqual(self.client.get(self.download_url(row),secure=True).status_code,200)

    def test_quota_and_csrf(self):
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.profiles[0].user)
        self.assertEqual(c.post(self.url,{"title":"test","document":image_file(),"accepted_copy":"on"},secure=True).status_code,403)
        with patch("config.catalog.documents.MAX_VENDOR_BYTES",1):
            self.assertEqual(self.upload().status_code,400)
        self.assertFalse(PrivateDocument.objects.exists())
        with patch("config.catalog.documents.MAX_DOCUMENTS",1):
            self.assertEqual(self.upload().status_code,302)
            self.assertEqual(self.upload().status_code,400)
        self.assertEqual(PrivateDocument.objects.count(),1)

    def test_audit_failure_guards_upload_and_download(self):
        with patch("config.catalog.documents.audit.append",side_effect=RuntimeError("ledger unavailable")):
            with self.assertRaises(RuntimeError):
                self.upload()
        self.assertFalse(PrivateDocument.objects.exists())
        self.assertEqual(self.upload().status_code,302)
        row=PrivateDocument.objects.get()
        with patch("config.catalog.documents.audit.append",side_effect=RuntimeError("ledger unavailable")):
            with self.assertRaises(RuntimeError):
                self.client.get(self.download_url(row),secure=True)
        self.assertFalse(AuditLedger.objects.filter(payload__event="document_download_authorized").exists())

    def test_immutability_and_integrity_failure(self):
        self.assertEqual(self.upload().status_code,302)
        row=PrivateDocument.objects.get()
        for op in ("update","delete"):
            with self.assertRaises(DatabaseError),transaction.atomic():
                rows=PrivateDocument.objects.filter(pk=row.pk)
                if op=="update":
                    rows.update(content=b"corrupt")
                else:
                    rows.delete()
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute("ALTER TABLE catalog_privatedocument DISABLE TRIGGER catalog_private_document_immutable")
        try:
            PrivateDocument.objects.filter(pk=row.pk).update(content=b"corrupt")
        finally:
            with connection.cursor() as cursor:
                cursor.execute("ALTER TABLE catalog_privatedocument ENABLE TRIGGER catalog_private_document_immutable")
        self.assertEqual(self.client.get(self.download_url(row),secure=True).status_code,503)
        self.assertFalse(AuditLedger.objects.filter(payload__event="document_download_authorized").exists())
