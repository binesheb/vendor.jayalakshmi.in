"""SRM-016 regression tests using synthetic credentials only."""
import re
import time
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from config import api_credentials, audit, mfa
from config.catalog.models import APICredential, AuditLedger, OrganizationalScope
from config.test_mfa import force_mfa_login

PASSWORD = "Synthetic-admin-only!829"


class APICredentialTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username="api-admin", password=PASSWORD)
        self.owner = User.objects.create_user(username="api-owner")
        self.owner.groups.add(Group.objects.get(name="Purchase"))
        self.scope = OrganizationalScope.objects.create(user=self.owner, unrestricted=True)
        self.manage = reverse("api_credentials")
        self.identity = reverse("api_identity")
        self.status = reverse("api_status")

    def issue(self, scopes=("identity:read",)):
        return api_credentials.issue(self.admin, self.owner, "Synthetic integration", scopes, 30)

    def admin_session(self, client=None, recent=True):
        client = client or self.client
        force_mfa_login(client, self.admin)
        session = client.session
        if recent:
            session[mfa.RECENT_KEY] = int(time.time())
        session.save()
        return client

    def data(self):
        return {"operation":"issue","label":"Synthetic service","owner":self.owner.pk,
            "scopes":["identity:read"],"days":30,"admin_password":PASSWORD,"identity_confirmed":"yes"}

    def test_issue_once_and_no_secret_in_database_or_audit(self):
        self.admin_session()
        response = self.client.post(self.manage, self.data(), secure=True)
        self.assertEqual(response.status_code, 201)
        self.assertIn("no-store", response["Cache-Control"])
        token = re.search(r"vp1\.[a-f0-9]{32}\.[A-Za-z0-9_-]{43}", response.content.decode())[0]
        row = APICredential.objects.get()
        self.assertEqual(row.secret_digest, api_credentials._digest(token.split(".")[-1]))
        self.assertNotIn(token.split(".")[-1], str(APICredential.objects.values().get()))
        self.assertNotIn(token.split(".")[-1], str(list(AuditLedger.objects.values_list("payload",flat=True))))
        self.assertNotContains(self.client.get(self.manage,secure=True), token)
        self.assertNotContains(self.client.get(self.manage,secure=True), row.secret_digest)
        self.assertEqual(AuditLedger.objects.filter(payload__event="api_credential_created").count(),1)
        self.assertTrue(audit.verify()[0])

    def test_scope_and_bearer_only(self):
        row, token = self.issue()
        c = Client()
        r = c.get(self.identity, secure=True, HTTP_AUTHORIZATION="Bearer "+token)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["credential_id"],str(row.pk))
        self.assertIn("no-store",r["Cache-Control"])
        self.assertNotIn("sessionid",r.cookies)
        self.assertEqual(c.get(self.status, secure=True, HTTP_AUTHORIZATION="Bearer "+token).status_code,403)
        _, other = self.issue(("service:read",))
        self.assertEqual(c.get(self.status,secure=True,HTTP_AUTHORIZATION="Bearer "+other).status_code,200)
        self.assertEqual(c.get(self.identity,secure=True,HTTP_AUTHORIZATION="Bearer "+other).status_code,403)
        force_mfa_login(c,self.admin)
        self.assertEqual(c.get(self.identity,secure=True).status_code,401)
        self.assertEqual(Client().get(self.manage,secure=True,HTTP_AUTHORIZATION="Bearer "+token).status_code,403)

    def test_invalid_transport_tokens_and_method(self):
        _, token = self.issue()
        for header in ("", "Basic "+token, "Bearer "+token+"x", "Bearer "+token[:-1]+("A" if token[-1]!="A" else "B"), "Bearer "+("x"*200)):
            r = self.client.get(self.identity,secure=True,HTTP_AUTHORIZATION=header)
            self.assertEqual(r.status_code,401)
            self.assertEqual(r.json(),{"error":"invalid_credential"})
            self.assertIn("Bearer",r["WWW-Authenticate"])
        self.assertEqual(self.client.get(self.identity,{"token":token},secure=True).status_code,401)
        self.assertEqual(self.client.get(self.identity,HTTP_AUTHORIZATION="Bearer "+token).status_code,403)
        self.assertEqual(self.client.post(self.identity,secure=True,HTTP_AUTHORIZATION="Bearer "+token).status_code,405)

    def test_expiry_and_revocation(self):
        row, token = self.issue()
        with patch("config.api_credentials.timezone.now",return_value=row.expires):
            self.assertEqual(self.client.get(self.identity,secure=True,HTTP_AUTHORIZATION="Bearer "+token).status_code,401)
        self.admin_session()
        payload={"operation":"revoke","credential":row.pk,"admin_password":PASSWORD,"identity_confirmed":"yes"}
        for _ in range(2):
            self.assertEqual(self.client.post(self.manage,payload,secure=True).status_code,302)
        row.refresh_from_db()
        self.assertEqual(row.revoked_by,self.admin)
        self.assertIsNotNone(row.revoked)
        self.assertEqual(Client().get(self.identity,secure=True,HTTP_AUTHORIZATION="Bearer "+token).status_code,401)
        self.assertEqual(AuditLedger.objects.filter(payload__event="api_credential_revoked").count(),1)
        self.assertTrue(audit.verify()[0])

    def test_current_owner_scope_role_vendor_and_active_flags(self):
        _, token = self.issue()
        def allowed():
            return Client().get(self.identity,secure=True,HTTP_AUTHORIZATION="Bearer "+token).status_code
        self.assertEqual(allowed(),200)
        self.scope.unrestricted=False
        self.scope.save()
        self.assertEqual(allowed(),401)
        self.scope.unrestricted=True
        self.scope.save()
        self.owner.groups.clear()
        self.assertEqual(allowed(),401)
        self.owner.groups.add(Group.objects.get(name="Purchase"),Group.objects.get_or_create(name="Vendor")[0])
        self.assertEqual(allowed(),401)
        self.owner.groups.remove(Group.objects.get(name="Vendor"))
        self.owner.is_active=False
        self.owner.save()
        self.assertEqual(allowed(),401)

    def test_invalid_issue_rejected_by_service(self):
        for scopes,days in (([],30),(["*"],30),(["masters:write"],30),(["identity:read"],0),(["identity:read"],91)):
            with self.assertRaises(ValidationError):
                api_credentials.issue(self.admin,self.owner,"Synthetic",scopes,days)
        with self.assertRaises(ValidationError):
            api_credentials.issue(self.owner,self.owner,"Synthetic",["identity:read"],30)
        self.scope.unrestricted=False
        self.scope.save()
        with self.assertRaises(ValidationError):
            self.issue()
        self.assertFalse(APICredential.objects.exists())

    def test_management_guards(self):
        force_mfa_login(self.client,self.owner)
        self.assertEqual(self.client.get(self.manage,secure=True).status_code,403)
        self.assertEqual(self.client.post(self.manage,self.data(),secure=True).status_code,403)
        self.admin_session(recent=False)
        self.assertEqual(self.client.post(self.manage,self.data(),secure=True).status_code,403)
        self.admin_session()
        self.assertEqual(self.client.get(self.manage).status_code,403)
        data=self.data()
        data["admin_password"]="wrong"
        self.assertEqual(self.client.post(self.manage,data,secure=True).status_code,403)
        c=self.admin_session(Client(enforce_csrf_checks=True))
        self.assertEqual(c.post(self.manage,self.data(),secure=True).status_code,403)
        self.assertFalse(APICredential.objects.exists())

    def test_audit_failure_rolls_back_issue_and_revoke(self):
        with patch("config.api_credentials.audit.append",side_effect=RuntimeError("integrity failure")):
            with self.assertRaises(RuntimeError):
                self.issue()
        self.assertFalse(APICredential.objects.exists())
        row,_=self.issue()
        with patch("config.api_credentials.audit.append",side_effect=RuntimeError("integrity failure")):
            with self.assertRaises(RuntimeError):
                api_credentials.revoke(self.admin,row.pk)
        row.refresh_from_db()
        self.assertIsNone(row.revoked)
