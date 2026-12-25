from django.http import HttpResponse, JsonResponse
from django.urls import path

def home(request):
    return HttpResponse("""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Jayalakshmi Vendor Portal</title></head><body style="font-family:system-ui;max-width:48rem;margin:4rem auto;padding:1rem"><h1>Jayalakshmi Vendor Portal</h1><p>Foundation preview. Vendor services are not yet available.</p></body></html>""")

def health(request):
    return JsonResponse({"status": "ok"})

urlpatterns = [path("", home), path("health/", health)]
