from django.contrib import admin
from .models import FoodTruck, FoodTruckMembership


@admin.register(FoodTruck)
class FoodTruckAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "is_open", "created_at")
    readonly_fields = ("created_by", "created_at", "updated_at")

    # Creation and ownership changes must pass through the domain services.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser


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
        return request.user.is_active and request.user.is_superuser
