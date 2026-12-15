from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import Cart, CartItem
from .services import quote_cart, line_price, MAX_OPTIONS


class StrictSerializer(serializers.Serializer):
    def validate(self, attrs):
        if set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError("Unexpected fields.")
        return attrs


class CreateCartSerializer(StrictSerializer):
    food_truck_id = serializers.IntegerField(min_value=1)


class AddItemSerializer(StrictSerializer):
    menu_item_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=99, default=1)
    option_ids = serializers.ListField(child=serializers.IntegerField(min_value=1),
                                       max_length=MAX_OPTIONS, required=False, default=list)
    special_instructions = serializers.CharField(max_length=500, allow_blank=True, default="")


class UpdateItemSerializer(StrictSerializer):
    quantity = serializers.IntegerField(min_value=1, max_value=99, required=False)
    option_ids = serializers.ListField(child=serializers.IntegerField(min_value=1),
                                       max_length=MAX_OPTIONS, required=False)
    special_instructions = serializers.CharField(max_length=500, allow_blank=True, required=False)


class MergeSerializer(StrictSerializer):
    guest_token = serializers.CharField(max_length=128, trim_whitespace=False)


class CartItemSerializer(serializers.ModelSerializer):
    menu_item_id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(source="menu_item.name", read_only=True)
    option_ids = serializers.PrimaryKeyRelatedField(source="options", many=True, read_only=True)

    class Meta:
        model = CartItem
        fields = ("id", "menu_item_id", "name", "quantity", "option_ids", "special_instructions")


class CartQuoteItemSerializer(CartItemSerializer):
    unit_price = serializers.CharField()
    line_total = serializers.CharField()
    validation_error = serializers.JSONField(allow_null=True)

    class Meta(CartItemSerializer.Meta):
        fields = CartItemSerializer.Meta.fields + ("unit_price", "line_total", "validation_error")


class CartQuoteSerializer(serializers.Serializer):
    currency = serializers.CharField()
    subtotal = serializers.CharField()
    checkout_eligible = serializers.BooleanField()
    items = CartQuoteItemSerializer(many=True)


class CartSerializer(serializers.ModelSerializer):
    food_truck_id = serializers.IntegerField(read_only=True)
    quote = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ("id", "food_truck_id", "status", "created_at", "updated_at", "quote")

    @extend_schema_field(CartQuoteSerializer)
    def get_quote(self, cart):
        rows, total, valid = quote_cart(cart)
        return {
            "currency": "AUD", "subtotal": str(total), "checkout_eligible": valid,
            "items": [{**CartItemSerializer(row["line"]).data,
                       "unit_price": str(row["unit_price"]), "line_total": str(row["line_total"]),
                       "validation_error": row["error"]} for row in rows],
        }
