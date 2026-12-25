from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.db import transaction, IntegrityError
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

class AccountForm(forms.Form):
    username = forms.CharField(max_length=150)
    name = forms.CharField(max_length=150)
    role = forms.ChoiceField(choices=[("Vendor","Vendor"),("Purchase","Purchase team")])
    password = forms.CharField(widget=forms.PasswordInput, strip=False)
    def clean_username(self):
        value = self.cleaned_data["username"].strip().lower()
        get_user_model()._meta.get_field("username").run_validators(value)
        if get_user_model().objects.filter(username__iexact=value).exists():
            raise forms.ValidationError("Username already exists.")
        return value
    def clean(self):
        data = super().clean()
        if data.get("password"):
            validate_password(data["password"], get_user_model()(username=data.get("username",""), first_name=data.get("name","")))
        return data

@never_cache
@require_http_methods(["GET","POST"])
def accounts(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if not request.user.is_superuser:
        return HttpResponseForbidden("Administrator access required.")
    form = AccountForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                data = form.cleaned_data
                user = get_user_model().objects.create_user(username=data["username"], first_name=data["name"], password=data["password"])
                user.groups.add(Group.objects.get_or_create(name=data["role"])[0], Group.objects.get_or_create(name="Password change required")[0])
            return redirect("manage_accounts")
        except IntegrityError:
            form.add_error("username","Username already exists.")
    users = get_user_model().objects.filter(is_superuser=False).prefetch_related("groups").order_by("username")
    return render(request,"accounts/manage.html",{"form":form,"accounts":users})
