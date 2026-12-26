from django.http import HttpResponse, JsonResponse
from django.urls import path
from django.conf import settings
from django.db import connections, DatabaseError
from django.views.decorators.http import require_safe
from django.views.decorators.cache import never_cache

def home(request):
    return HttpResponse("""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Jayalakshmi Vendor Portal</title></head><body style="font-family:system-ui;max-width:48rem;margin:4rem auto;padding:1rem"><h1>Jayalakshmi Vendor Portal</h1><p>Foundation preview. Vendor services are not yet available.</p></body></html>""")

@never_cache
@require_safe
def health(request):
    if "default" in settings.DATABASES:
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError:
            return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})

urlpatterns = [path("health/", health, name="health")]

if "django.contrib.auth" in settings.INSTALLED_APPS:
    from config import account_views, user_management, role_management, scope_management, mfa_views, api_credentials, api_management, approval_views, session_views
    from config.rbac import internal
    from config.catalog import views as catalog_views, products, review, allocation, notifications, reports, documents, incidents

    from django.shortcuts import redirect, render
    from django.contrib.auth import logout
    from django.http import HttpResponseForbidden
    from django.views.decorators.http import require_http_methods

    def workspace_role(user):
        if user.is_superuser:
            return "admin"
        if internal(user):
            return "purchase"
        if user.groups.filter(name="Vendor").exists():
            return "vendor"
        return None

    def workspace(role):
        @never_cache
        @require_http_methods(["GET", "HEAD", "POST"])
        def view(request):
            if not request.user.is_authenticated:
                return account_views.sign_in(request)
            if workspace_role(request.user) != role:
                return HttpResponseForbidden("This account cannot access this workspace.")
            return account_views.dashboard(request)
        return view

    @never_cache
    def landing(request):
        if not request.user.is_authenticated:
            return account_views.sign_in(request)
        role = workspace_role(request.user)
        if role is None:
            return HttpResponseForbidden("No workspace assigned.")
        return redirect({"admin": "admin_workspace", "purchase": "purchase_workspace",
                         "vendor": "vendor_workspace"}[role])

    urlpatterns += [
        path("accounts/sessions/", session_views.sessions, name="my_sessions"),
        path("admin/accounts/<int:user_id>/sessions/", session_views.sessions, name="admin_sessions"),
        path("admin/approvals/", approval_views.queue, name="approval_queue"),
        path("admin/approvals/<uuid:pk>/", approval_views.detail, name="approval_detail"),
        path("security/incidents/", incidents.register, name="incident_register"),
        path("security/incidents/<uuid:pk>/", incidents.detail, name="incident_detail"),
        path("documents/", documents.documents, name="private_documents"),
        path("documents/<uuid:pk>/download/", documents.download, name="private_document_download"),
        path("admin/api-credentials/", api_management.credentials, name="api_credentials"),
        path("api/v1/identity/", api_credentials.identity, name="api_identity"),
        path("api/v1/status/", api_credentials.status, name="api_status"),
        path("purchase/review/<uuid:pk>/allocation/", allocation.allocate, name="allocate_product"),
        path("purchase/review/", review.queue, name="review_queue"),
        path("purchase/review/<uuid:pk>/", review.detail, name="review_detail"),
        path("purchase/review/<uuid:pk>/photo/", review.photo, name="review_photo"),
        path("reports/", reports.reports, name="reports"),
        path("admin/activity/", reports.activity, name="admin_activity"),
        path("notifications/", notifications.inbox, name="notifications"),
        path("notifications/read/", notifications.mark_read, name="notifications_read"),
        path("products/", products.history, name="product_history"),
        path("products/<uuid:original>/alternative/", products.edit, name="product_alternative"),
        path("products/new/", products.edit, name="product_new"),
        path("products/<uuid:pk>/edit/", products.edit, name="product_edit"),
        path("products/<uuid:pk>/photo/", products.photo, name="product_photo"),
        path("", workspace("vendor"), name="vendor_workspace"),
        path("admin/accounts/<int:user_id>/toggle/", user_management.toggle_account, name="toggle_account"),
        path("admin/accounts/<int:user_id>/reset/", user_management.reset_account, name="reset_account"),
        path("admin/catalog/<str:section>/", catalog_views.manage, name="catalog_manage"),
        path("admin/catalog/<str:section>/<int:pk>/", catalog_views.manage, name="catalog_edit"),
        path("admin/scopes/", scope_management.scopes, name="manage_scopes"),
        path("admin/roles/", role_management.roles, name="manage_roles"),
        path("admin/accounts/", user_management.accounts, name="manage_accounts"),
        path("admin", workspace("admin"), name="admin_workspace"),
        path("admin/", workspace("admin")),
        path("purchase", workspace("purchase"), name="purchase_workspace"),
        path("purchase/", workspace("purchase")),
        path("accounts/dashboard/", landing, name="dashboard"),
        path("accounts/mfa/", mfa_views.challenge, name="mfa_challenge"),
        path("accounts/mfa/manage/", mfa_views.manage, name="mfa_manage"),
        path("accounts/mfa/policy/", mfa_views.policy, name="mfa_policy"),
        path("accounts/mfa/passkey/<str:kind>/options/", mfa_views.passkey_options, name="mfa_passkey_options"),
        path("accounts/mfa/passkey/<str:kind>/verify/", mfa_views.passkey_verify, name="mfa_passkey_verify"),
        path("accounts/login/", account_views.sign_in, name="login"),
        path("accounts/logout/", account_views.sign_out, name="logout"),
        path("accounts/password/change/", account_views.change_password, name="change_password"),
    ]
else:
    urlpatterns += [path("", home)]

