from django.contrib.auth import get_user_model
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe, require_POST
from .models import Notification
from config.vendor_access import visible_notifications

def notify(user, message, product=None):
    Notification.objects.create(recipient=user,message=message,product=product)

def notify_purchase(message,product):
    users=get_user_model().objects.filter(is_active=True,groups__name="Purchase").exclude(groups__name="Vendor").distinct()
    for user in users:
        notify(user,message,product)

def notify_admin(message):
    for user in get_user_model().objects.filter(is_active=True,is_superuser=True):
        notify(user,message)

@never_cache
@require_safe
def inbox(request):
    if not request.user.is_authenticated:
        return redirect("login")
    from .review import allowed
    from django.core.paginator import Paginator
    records=visible_notifications(request.user).order_by("-pk")
    return render(request,"accounts/notifications.html",{"records":Paginator(records,30).get_page(request.GET.get("page")),"unread":records.filter(read=False).count(),"can_review":allowed(request.user)})

@never_cache
@require_POST
def mark_read(request):
    if not request.user.is_authenticated:
        return HttpResponseForbidden()
    visible_notifications(request.user).filter(read=False).update(read=True)
    return redirect("notifications")
