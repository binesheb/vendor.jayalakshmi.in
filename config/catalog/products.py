import io
from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe
from PIL import Image, ImageOps, UnidentifiedImageError
from .models import Product, Master, VendorProfile, Allocation

from config.vendor_access import active_vendor, owned_products
from config import audit as activity_audit

def vendor(request):
    return active_vendor(request.user)

def vendor_denied(request):
    if request.user.is_authenticated and request.user.groups.filter(name="Vendor").exists() and not request.user.is_superuser and not request.user.groups.filter(name="Purchase").exists():
        if not VendorProfile.objects.filter(user=request.user).exists():
            return HttpResponseForbidden("Your login account is active, but your vendor business profile has not been created. Contact the administrator.")
        return HttpResponseForbidden("Your vendor business profile is inactive. Contact the administrator.")
    return HttpResponseForbidden("Vendor access required.")

class ProductForm(forms.ModelForm):
    photo = forms.FileField(widget=forms.ClearableFileInput(attrs={"accept":"image/jpeg,image/png,image/webp"}))
    class Meta:
        model = Product
        fields = ["category","fabric","design","colour","quantity","price","lead_days"]
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for kind in ("category","fabric","design","colour"):
            self.fields[kind].queryset = Master.objects.filter(kind=kind,active=True)
        if not self.instance._state.adding:
            self.fields["photo"].required = False
    def clean_photo(self):
        file = self.cleaned_data.get("photo")
        if not file:
            return None
        if file.size > 12*1024*1024:
            raise ValidationError("Maximum photo size is 12 MB.")
        try:
            with Image.open(file) as image:
                if image.format not in ("JPEG","PNG","WEBP") or image.width*image.height > 25000000:
                    raise ValidationError("Use JPEG, PNG or WebP up to 25 megapixels.")
                image = ImageOps.exif_transpose(image)
                image.thumbnail((1600,1600))
                output = io.BytesIO()
                image.convert("RGB").save(output,format="JPEG",quality=85)
                return output.getvalue()
        except (OSError,ValueError,Image.DecompressionBombError,UnidentifiedImageError):
            raise ValidationError("Invalid photo.")

@never_cache
@require_safe
def history(request):
    profile = vendor(request)
    if not profile:
        return vendor_denied(request)
    from django.db.models import Prefetch
    return render(request,"accounts/products.html",{"products":owned_products(profile).defer("photo").select_related("alternative_to").prefetch_related("decision_set",Prefetch("alternatives",queryset=owned_products(profile).defer("photo")),Prefetch("allocation_set",queryset=Allocation.objects.filter(confirmed=True),to_attr="confirmed_allocations")).order_by("-created")})

@never_cache
@require_http_methods(["GET","POST"])
def edit(request, pk=None, original=None):
    from django.db import transaction
    profile = vendor(request)
    if not profile:
        return vendor_denied(request)
    with transaction.atomic():
        # Ownership checks join the nullable alternative parent. Lock only the product row.
        parent = get_object_or_404(owned_products(profile).select_for_update(of=("self",)).defer("photo"),pk=original,status="alternative") if original else None
        product = get_object_or_404(owned_products(profile).select_for_update(of=("self",)),pk=pk,status="draft") if pk else Product(vendor=profile,alternative_to=parent)
        form = ProductForm(request.POST if request.method=="POST" else None,request.FILES if request.method=="POST" else None,instance=product)
        if request.method=="POST" and form.is_valid():
            product = form.save(commit=False)
            if form.cleaned_data["photo"]:
                product.photo = form.cleaned_data["photo"]
            if product.alternative_to_id and not Product.objects.filter(pk=product.alternative_to_id,vendor=profile,status="alternative").exists():
                return HttpResponseForbidden("Alternative request is no longer open.")
            product.status = "submitted" if request.POST.get("action")=="submit" else "draft"
            product.save()
            if product.status == "submitted":
                from .notifications import notify_purchase
                notify_purchase("Alternative submitted" if product.alternative_to_id else "New product submitted",product)
            activity_audit.product(request.user,product)
            return redirect("product_history")
    return render(request,"accounts/product_form.html",{"form":form,"product":product,"parent":parent or product.alternative_to,"colour_swatches":dict(Master.objects.filter(kind="colour",active=True).values_list("pk","code"))})

@never_cache
@require_safe
def photo(request, pk):
    profile = vendor(request)
    if not profile:
        return vendor_denied(request)
    product = get_object_or_404(owned_products(profile),pk=pk)
    return HttpResponse(bytes(product.photo),content_type="image/jpeg")
