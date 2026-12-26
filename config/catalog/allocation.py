from django import forms
from django.db import transaction
from django.http import HttpResponseForbidden, HttpResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from .models import Product, Master, Allocation
from config.rbac import permitted
from config import audit as activity_audit

@never_cache
@require_http_methods(["GET","POST"])
def allocate(request, pk):
    if not permitted(request.user,"allocation_read") or (request.method=="POST" and not permitted(request.user,"allocation_write")):
        return HttpResponseForbidden("Purchase access required.")
    with transaction.atomic():
        product = get_object_or_404(Product.objects.select_for_update().defer("photo"),pk=pk,status="approved")
        latest = Allocation.objects.filter(product=product).order_by("-pk").first()
        shops = list(Master.objects.filter(kind="showroom",active=True))
        class AllocationForm(forms.Form):
            mode = forms.ChoiceField(choices=[(k,v) for k,v in [("central","Centralised"),("direct","Direct showroom")] if product.vendor.mode in (k,"both")])
            expected = forms.IntegerField(widget=forms.HiddenInput,min_value=0)
        form = AllocationForm(request.POST if request.method=="POST" else None,initial={"expected":latest.pk if latest else 0,"mode":latest.mode if latest else None})
        for shop in shops:
            form.fields["shop_"+str(shop.pk)] = forms.IntegerField(label=shop.name,min_value=0,max_value=product.quantity,initial=(latest.quantities.get(str(shop.pk),0) if latest else 0))
        if request.method=="POST" and form.is_valid():
            if form.cleaned_data["expected"] != (latest.pk if latest else 0):
                return HttpResponse("Allocation changed. Reload before saving.",status=409)
            if latest and latest.confirmed:
                return HttpResponse("Confirmed allocation is locked.",status=409)
            if request.POST.get("action") not in ("draft","confirm"):
                return HttpResponse("Invalid action.",status=400)
            quantities = {str(s.pk):form.cleaned_data["shop_"+str(s.pk)] for s in shops}
            total = sum(quantities.values())
            confirmed = request.POST.get("action")=="confirm"
            if total>product.quantity or (confirmed and total==0):
                form.add_error(None,"Allocation must not exceed available quantity; confirmation requires a positive total.")
            else:
                entry = Allocation.objects.create(product=product,actor=request.user,mode=form.cleaned_data["mode"],quantities=quantities,total=total,value=product.price*total,confirmed=confirmed)
                if confirmed:
                    from .notifications import notify
                    notify(product.vendor.user,"Showroom allocation confirmed",product)
                activity_audit.allocation(entry)
                return redirect("allocate_product",pk=pk)
        history = list(Allocation.objects.filter(product=product).select_related("actor").order_by("-pk"))
        names = {str(s.pk):s.name for s in Master.objects.filter(kind="showroom")}
        for item in history:
            item.lines = [(names.get(key,key),qty) for key,qty in item.quantities.items() if qty]
        return render(request,"accounts/allocation.html",{"product":product,"form":form,"latest":latest,"history":history})
