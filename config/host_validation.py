import ipaddress
import os
from django.http import HttpResponseBadRequest
from django.http.request import split_domain_port

class NumericOrConfiguredHostMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.names = {"localhost", "vendor.jayalakshmi.in", "nms.jayalakshmi.in"}
        self.names.update(name.strip().strip(chr(39) + chr(34)).lower().rstrip(".") for name in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if name.strip())

    def __call__(self, request):
        domain, _ = split_domain_port(request.get_host().lower())
        domain = domain.rstrip(".")
        if domain not in self.names:
            try:
                ipaddress.ip_address(domain.strip("[]"))
            except ValueError:
                return HttpResponseBadRequest("Invalid host. Use the configured domain or numeric server IP.")
        return self.get_response(request)
