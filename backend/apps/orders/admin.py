from django.contrib import admin
from .models import Order, OrderItem, OrderItemOption, OrderStatusHistory, OrderEvent


class ReadOnlyOrderAdmin(admin.ModelAdmin):
    exclude = ("guest_token_hash",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser


admin.site.register(Order, ReadOnlyOrderAdmin)


class ReadOnlyRelatedAdmin(ReadOnlyOrderAdmin):
    exclude = ()


for model in (OrderItem, OrderItemOption, OrderStatusHistory, OrderEvent):
    admin.site.register(model, ReadOnlyRelatedAdmin)
