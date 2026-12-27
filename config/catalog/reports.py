import csv
from collections import defaultdict
from decimal import Decimal
from django import forms
from django.db.models import Count, Min, Sum, Avg, F, DurationField, ExpressionWrapper
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from .models import Product, Allocation, Decision, Master, VendorProfile, AuditEvent
from config.rbac import permitted

class Filters(forms.Form):
    start = forms.DateField(required=False,widget=forms.DateInput(attrs={"type":"date"}))
    end = forms.DateField(required=False,widget=forms.DateInput(attrs={"type":"date"}))
    vendor = forms.ModelChoiceField(queryset=VendorProfile.objects.order_by("business_name"),required=False)
    def clean(self):
        data=super().clean()
        if data.get("start") and data.get("end") and data["start"]>data["end"]:
            raise forms.ValidationError("Start must precede end.")
        return data

def safe_cell(value):
    if isinstance(value,str) and (value.lstrip().startswith(("=","+","-","@")) or value.startswith(("\t","\r","\n"))):
        return "'"+value
    return value

@never_cache
@require_safe
def reports(request):
    if not permitted(request.user,"reports_read"):
        return HttpResponseForbidden("Purchase access required.")
    form=Filters(request.GET)
    if not form.is_valid():
        return render(request,"accounts/reports.html",{"form":form},status=400)
    products=Product.objects.exclude(status="draft")
    allocations=Allocation.objects.filter(confirmed=True)
    data=form.cleaned_data
    for field,lookup in (("start","created__date__gte"),("end","created__date__lte")):
        if data.get(field):
            products=products.filter(**{lookup:data[field]})
            allocations=allocations.filter(**{lookup:data[field]})
    if data.get("vendor"):
        products=products.filter(vendor=data["vendor"])
        allocations=allocations.filter(product__vendor=data["vendor"])
    statuses=dict(Product._meta.get_field("status").choices)
    counts={row["status"]:row["n"] for row in products.values("status").annotate(n=Count("pk"))}
    total=sum(counts.values())
    summary=allocations.aggregate(quantity=Sum("total"),value=Sum("value"))
    rows=[]
    def add(section,label,count,quantity="",value=""):
        rows.append((section,label,count,quantity,value))
    for key,label in statuses.items():
        if key!="draft":
            add("Product status",label,counts.get(key,0))
    for row in products.values("vendor__vendor_code","vendor__business_name").annotate(n=Count("pk")).order_by("vendor__vendor_code"):
        add("Vendor",f'{row["vendor__vendor_code"]} · {row["vendor__business_name"]}',row["n"])
    for field,label in (("category__name","Category"),("fabric__name","Fabric")):
        for row in products.values(field).annotate(n=Count("pk")).order_by(field):
            add(label,row[field],row["n"])
    for row in allocations.values("mode").annotate(n=Count("pk"),qty=Sum("total"),amount=Sum("value")):
        add("Purchasing mode",dict(Allocation._meta.get_field("mode").choices).get(row["mode"],row["mode"]),row["n"],row["qty"],row["amount"])
    shops={str(pk):name for pk,name in Master.objects.filter(kind="showroom").values_list("pk","name")}
    totals=defaultdict(lambda:[0,0,Decimal("0")])
    for allocation in allocations.select_related("product").defer("product__photo").iterator():
        for key,qty in allocation.quantities.items():
            if qty:
                entry=totals[key]
                entry[0]+=1
                entry[1]+=qty
                entry[2]+=allocation.product.price*qty
    for key,entry in sorted(totals.items()):
        add("Showroom",shops.get(key,"Unknown showroom "+key),*entry)
    durations=products.annotate(first_decision=Min("decision__created")).filter(first_decision__isnull=False).aggregate(avg=Avg(ExpressionWrapper(F("first_decision")-F("created"),output_field=DurationField())))
    avg=durations["avg"]
    if request.GET.get("format")=="csv":
        response=HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"]='attachment; filename="purchasing-report.csv"'
        writer=csv.writer(response)
        writer.writerow(["Section","Name","Count","Quantity","Value INR"])
        writer.writerows([[safe_cell(v) for v in row] for row in rows])
        return response
    query=request.GET.copy()
    query["format"]="csv"
    return render(request,"accounts/reports.html",{"form":form,"rows":rows,"total":total,"approved":counts.get("approved",0),"rejected":counts.get("rejected",0),"approval_rate":round(100*counts.get("approved",0)/total,1) if total else 0,"active_vendors":VendorProfile.objects.filter(active=True,user__is_active=True).count(),"quantity":summary["quantity"] or 0,"value":summary["value"] or 0,"avg_hours":round(avg.total_seconds()/3600,1) if avg is not None else None,"csv_query":query.urlencode()})

@never_cache
@require_safe
def activity(request):
    if not permitted(request.user,"audit_read"):
        return HttpResponseForbidden("Administrator access required.")
    from django.core.paginator import Paginator
    from .models import LoginSecurityEvent, AuditLedger
    records=AuditEvent.objects.select_related("actor","target").order_by("-pk")
    security=LoginSecurityEvent.objects.order_by("-pk")
    ledger=AuditLedger.objects.order_by("-sequence")
    return render(request,"accounts/activity.html",{"records":Paginator(records,50).get_page(request.GET.get("page")),
        "security":Paginator(security,50).get_page(request.GET.get("security_page")),
        "ledger":Paginator(ledger,50).get_page(request.GET.get("ledger_page"))})
