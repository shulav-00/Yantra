from rest_framework import serializers
from .models import Order, OrderItem, OrderItemOption, OrderStatusHistory


class StrictSerializer(serializers.Serializer):
    def validate(self, attrs):
        if set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError("Unexpected fields.")
        return attrs


class CheckoutSerializer(StrictSerializer):
    cart_id = serializers.IntegerField(min_value=1)
    expected_total = serializers.DecimalField(max_digits=20, decimal_places=2, min_value=0)


class ActionSerializer(StrictSerializer):
    reason = serializers.CharField(max_length=500, allow_blank=True, default="")
    preparation_minutes = serializers.IntegerField(min_value=1, max_value=240, required=False)


class CancelSerializer(StrictSerializer):
    reason = serializers.CharField(max_length=500, allow_blank=True, default="")


class OrderOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItemOption
        fields = ("name", "group_name", "price_delta")


class OrderItemSerializer(serializers.ModelSerializer):
    options = OrderOptionSerializer(many=True, read_only=True)

    class Meta:
        model = OrderItem
        fields = ("id", "menu_item", "name", "quantity", "base_price", "unit_price",
                  "line_total", "special_instructions", "options")


class HistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ("previous_status", "status", "reason", "created_at")


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    history = HistorySerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = ("id", "food_truck", "truck_name", "pickup_location", "collection_number",
                  "status", "total", "currency", "expected_ready_at", "cancellation_requested",
                  "created_at", "expires_at", "updated_at", "items", "history")
        read_only_fields = fields


class CheckoutResponseSerializer(OrderSerializer):
    guest_order_token = serializers.CharField(read_only=True, required=False)

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + ("guest_order_token",)
