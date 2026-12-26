from django import forms
from django.db import transaction
from django.http import HttpResponseForbidden, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe, require_http_methods
from .models import Product, Decision, Master, VendorProfile

from config.rbac import permitted
from config import audit as activity_audit

def allowed(user):
    return permitted(user,"review_read")

class DecisionForm(forms.Form):
    decision = forms.ChoiceField(choices=Decision.CHOICES)
    remarks = forms.CharField(max_length=2000,widget=forms.Textarea(attrs={"rows":3}))
    expected = forms.IntegerField(min_value=0,widget=forms.HiddenInput)

@never_cache
@require_safe
def queue(request):
    if not allowed(request.user):
        return HttpResponseForbidden("Purchase access required.")
    products = Product.objects.exclude(status="draft").defer("photo").select_related("vendor","category","fabric","design","colour").order_by("-created")
    for key in ("vendor","category","fabric","design","colour"):
        value = request.GET.get(key,"")
        if value.isdecimal() and len(value)<19:
            products = products.filter(**{key+"_id":int(value)})
    status = request.GET.get("status","")
    if status in dict(Product._meta.get_field("status").choices) and status!="draft":
        products = products.filter(status=status)
    from django.core.paginator import Paginator
    return render(request,"accounts/review_queue.html",{"products":Paginator(products,24).get_page(request.GET.get("page")),"masters":Master.objects.exclude(kind="showroom"),"vendors":VendorProfile.objects.all(),"statuses":Product._meta.get_field("status").choices})

@never_cache
@require_http_methods(["GET","POST"])
def detail(request,pk):
    if not allowed(request.user) or (request.method=="POST" and not permitted(request.user,"review_decide")):
        return HttpResponseForbidden("Purchase access required.")
    with transaction.atomic():
        product = get_object_or_404(Product.objects.select_for_update().defer("photo"),pk=pk)
        if product.status=="draft":
            return HttpResponseForbidden("Draft is private.")
        history = Decision.objects.filter(product=product).select_related("actor").order_by("-pk")
        version = history.count()
        form = DecisionForm(request.POST if request.method=="POST" else None,initial={"expected":version})
        if request.method=="POST" and form.is_valid():
            if form.cleaned_data["expected"]!=version or product.status not in ("submitted","hold"):
                return HttpResponse("Decision changed or product already finalised. Reload the page.",status=409)
            state = form.cleaned_data["decision"]
            entry = Decision.objects.create(product=product,actor=request.user,previous=product.status,decision=state,remarks=form.cleaned_data["remarks"])
            product.status=state
            product.save(update_fields=["status"])
            from .notifications import notify
            notify(product.vendor.user,"Product: "+product.get_status_display(),product)
            activity_audit.decision(entry)
            return redirect("review_detail",pk=pk)
        return render(request,"accounts/review_detail.html",{"product":product,"history":history,"form":form})

@never_cache
@require_safe
def photo(request,pk):
    if not allowed(request.user):
        return HttpResponseForbidden("Purchase access required.")
    product=get_object_or_404(Product.objects.exclude(status="draft"),pk=pk)
    return HttpResponse(bytes(product.photo),content_type="image/jpeg")
