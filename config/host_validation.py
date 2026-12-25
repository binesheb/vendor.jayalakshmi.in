import ipaddress
import os
from django.http import HttpResponseBadRequest
from django.http.request import split_domain_port

class NumericOrConfiguredHostMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.names = {name.strip().lower() for name in os.environ.get(
            "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,vendor.jayalakshmi.in"
        ).split(",") if name.strip()}

    def __call__(self, request):
        domain, _ = split_domain_port(request.get_host())
        if domain not in self.names:
            try:
                ipaddress.IPv4Address(domain)
            except ValueError:
                return HttpResponseBadRequest("Invalid host.")
        return self.get_response(request)
