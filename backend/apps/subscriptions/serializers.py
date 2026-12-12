from rest_framework import serializers
from .models import SubscriptionPlan, Subscription, UsageSession, BillingRecord


class StrictSerializer(serializers.Serializer):
    def validate(self, attrs):
        if set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError("Unexpected fields.")
        return attrs


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = ("id", "name", "description", "audience", "billing_model", "rate", "is_active",
                  "features", "max_menus", "max_menu_items", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        if set(self.initial_data) - {name for name, field in self.fields.items() if not field.read_only}:
            raise serializers.ValidationError("Unexpected or read-only fields.")
        def value(name, default=None):
            return attrs.get(name, getattr(self.instance, name, default))
        audience = value("audience")
        billing = value("billing_model")
        rate = value("rate", 0)
        if self.instance and (audience != self.instance.audience or billing != self.instance.billing_model):
            raise serializers.ValidationError("Audience and billing model cannot change; create a new plan.")
        valid = {"truck": {"hourly", "free"}, "customer": {"monthly", "free"}}
        if billing not in valid.get(audience, set()):
            raise serializers.ValidationError("Billing model is incompatible with audience.")
        if (billing == "free" and rate != 0) or (billing != "free" and rate <= 0):
            raise serializers.ValidationError("Free plans require zero rate; paid plans require a positive rate.")
        if not isinstance(value("features", {}), dict):
            raise serializers.ValidationError({"features": "Use an object of feature settings."})
        if audience == "customer" and (value("max_menus") is not None or value("max_menu_items") is not None):
            raise serializers.ValidationError("Catalogue limits are only for food truck plans.")
        return attrs


class SubscribeSerializer(StrictSerializer):
    plan_id = serializers.IntegerField(min_value=1)
    food_truck_id = serializers.IntegerField(min_value=1, required=False)
    user_id = serializers.IntegerField(min_value=1, required=False)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if "food_truck_id" in attrs and "user_id" in attrs:
            raise serializers.ValidationError("Choose only one subject.")
        return attrs


class SubscriptionSerializer(serializers.ModelSerializer):
    plan_name = serializers.CharField(source="plan.name", read_only=True)

    class Meta:
        model = Subscription
        fields = ("id", "plan", "plan_name", "food_truck", "user", "status", "agreed_rate",
                  "billing_model", "created_at", "cancelled_at")
        read_only_fields = fields


class UsageSerializer(serializers.ModelSerializer):
    class Meta:
        model = UsageSession
        fields = ("id", "subscription", "food_truck", "started_at", "ended_at", "hourly_rate")
        read_only_fields = fields


class BillingSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillingRecord
        fields = ("id", "usage_session", "billable_seconds", "amount", "currency", "created_at")
        read_only_fields = fields
