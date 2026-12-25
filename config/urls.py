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
    from config import account_views

    urlpatterns += [
        path("", account_views.dashboard, name="dashboard"),
        path("accounts/login/", account_views.sign_in, name="login"),
        path("accounts/logout/", account_views.sign_out, name="logout"),
        path("accounts/password/change/", account_views.change_password, name="change_password"),
    ]
else:
    urlpatterns += [path("", home)]

