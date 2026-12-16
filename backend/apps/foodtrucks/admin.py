from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django import forms
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from apps.accounts.services import is_platform_admin
from .models import FoodTruck, FoodTruckMembership
from .services import change_membership


class OwnerForm(forms.Form):
    user = forms.ModelChoiceField(queryset=get_user_model().objects.none())
    operation = forms.ChoiceField(choices=[("add", "Assign owner"), ("remove", "Remove owner")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["user"].queryset = get_user_model().objects.order_by("username")


@admin.register(FoodTruck)
class FoodTruckAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "is_open", "created_at", "manage_owners")
    readonly_fields = ("created_by", "created_at", "updated_at", "manage_owners")
    fields = ("name", "description", "location", "is_active", "is_open", "auto_accept_orders",
              "created_by", "created_at", "updated_at", "manage_owners")

    @admin.display(description="Ownership")
    def manage_owners(self, obj):
        if not obj or not obj.pk:
            return "Save the truck first."
        return format_html('<a href="{}">Manage owners</a>',
                           reverse("admin:foodtrucks_foodtruck_owners", args=[obj.pk]))

    def get_urls(self):
        return [
            path("<int:truck_id>/owners/", self.admin_site.admin_view(self.owners_view),
                 name="foodtrucks_foodtruck_owners"),
        ] + super().get_urls()

    def owners_view(self, request, truck_id):
        if not is_platform_admin(request.user):
            raise PermissionDenied
        truck = get_object_or_404(FoodTruck, pk=truck_id)
        form = OwnerForm(request.POST if request.method == "POST" else None)
        if request.method == "POST" and form.is_valid():
            try:
                change_membership(actor=request.user, truck=truck, user=form.cleaned_data["user"],
                                  add=form.cleaned_data["operation"] == "add")
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, "Food truck ownership updated.")
                return redirect("admin:foodtrucks_foodtruck_owners", truck_id)
        return TemplateResponse(request, "admin/foodtrucks/owners.html", {
            **self.admin_site.each_context(request), "title": f"Manage owners: {truck.name}",
            "truck": truck, "form": form,
            "memberships": truck.memberships.select_related("user").order_by("user__username"),
            "opts": self.model._meta,
        })

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return is_platform_admin(request.user)


@admin.register(FoodTruckMembership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("food_truck", "user", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return is_platform_admin(request.user)
