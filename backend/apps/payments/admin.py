from django.contrib import admin
from .models import PaymentAccount, Invoice, InvoiceItem, Payment, PaymentAttempt, Refund, WebhookEvent, PaymentEventReceipt


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser


for model in (PaymentAccount, Invoice, InvoiceItem, Payment, PaymentAttempt, Refund, WebhookEvent, PaymentEventReceipt):
    admin.site.register(model, ReadOnlyAdmin)
