from django.contrib.auth import get_user_model
from rest_framework import serializers
from .models import FoodTruck


class FoodTruckSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodTruck
        fields = ("id", "name", "description", "location", "is_active", "is_open", "auto_accept_orders", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        unexpected = set(self.initial_data) - set(self.fields)
        if unexpected:
            raise serializers.ValidationError("Unexpected fields.")
        return attrs


class PublicFoodTruckSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodTruck
        fields = ("id", "name", "description", "location", "is_open")
        read_only_fields = fields


class MembershipSerializer(serializers.Serializer):
    user_id = serializers.PrimaryKeyRelatedField(
        source="user", queryset=get_user_model().objects.all()
    )
