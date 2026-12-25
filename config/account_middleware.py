"""Prevent restricted accounts from accessing application views."""
from django.shortcuts import redirect

PASSWORD_CHANGE_GROUP = "Password change required"
ALLOWED_VIEWS = frozenset({"change_password", "logout"})

class PasswordChangeRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not request.user.is_authenticated:
            return None
        if request.resolver_match and request.resolver_match.view_name in ALLOWED_VIEWS:
            return None
        if request.user.groups.filter(name=PASSWORD_CHANGE_GROUP).exists():
            return redirect("change_password")
        return None
