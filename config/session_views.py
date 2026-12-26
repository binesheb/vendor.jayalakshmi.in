"""Self-service and administrator session management."""
from django.contrib.auth import get_user_model, logout
from django.core.paginator import Paginator
from django.http import HttpResponseBadRequest, HttpResponseForbidden, Http404
from django.shortcuts import get_object_or_404,redirect,render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
import uuid

from config import session_security
from config.password_security import authorize_admin_reset


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def sessions(request,user_id=None):
    if not request.is_secure() or not request.user.is_authenticated or not request.user.is_active:
        return HttpResponseForbidden()
    admin=user_id is not None
    if admin:
        if not request.user.is_superuser:
            return HttpResponseForbidden()
        # Same target boundary as existing account administration. Admin self-service uses own page.
        user=get_object_or_404(get_user_model(),pk=user_id,is_superuser=False,is_staff=False)
    else:
        user=request.user
    current=getattr(request,"portal_session",None)
    if current is None:
        return HttpResponseForbidden()
    if request.method=="POST":
        if admin and not authorize_admin_reset(request):
            return HttpResponseForbidden("Recent MFA, administrator password and confirmation required.")
        operation=request.POST.get("operation")
        if operation=="one":
            try:
                pk=uuid.UUID(request.POST.get("session",""))
            except ValueError:
                return HttpResponseBadRequest("Invalid session.")
            if not session_security.revoke_one(request.user,user,pk):
                raise Http404()
            if not admin and current.pk==pk:
                logout(request)
                return redirect("login")
        elif operation=="all":
            session_security.revoke_all(request.user,user,except_id=None if admin else current.pk)
        else:
            return HttpResponseBadRequest("Invalid operation.")
        return redirect("admin_sessions",user_id=user.pk) if admin else redirect("my_sessions")
    page=Paginator(session_security.active_sessions(user).order_by("-last_seen","pk"),30).get_page(request.GET.get("page"))
    return render(request,"accounts/sessions.html",{"target":user,"page":page,"admin_mode":admin,"current_id":current.pk})
