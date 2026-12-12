from django.contrib import admin
from .models import SubscriptionPlan, Subscription, UsageSession, BillingRecord


class ReadOnlySubscriptionAdmin(admin.ModelAdmin):
    # All plan changes and billing transitions use validated REST services.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser


for model in (SubscriptionPlan, Subscription, UsageSession, BillingRecord):
    admin.site.register(model, ReadOnlySubscriptionAdmin)
