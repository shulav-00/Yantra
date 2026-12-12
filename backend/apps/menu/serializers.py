from rest_framework import serializers
from .models import Menu, MenuCategory, MenuItem, ModifierGroup, ModifierOption


class StrictModelSerializer(serializers.ModelSerializer):
    def validate(self, attrs):
        writable = {name for name, field in self.fields.items() if not field.read_only}
        if set(self.initial_data) - writable:
            raise serializers.ValidationError("Unexpected or read-only fields.")
        return attrs


class MenuSerializer(StrictModelSerializer):
    class Meta:
        model = Menu
        fields = ("id", "food_truck", "created_by", "name", "description", "is_active", "created_at", "updated_at")
        read_only_fields = ("id", "food_truck", "created_by", "created_at", "updated_at")


class CategorySerializer(StrictModelSerializer):
    class Meta:
        model = MenuCategory
        fields = ("id", "menu", "name", "sort_order", "is_active")
        read_only_fields = ("id", "menu")


class ItemSerializer(StrictModelSerializer):
    class Meta:
        model = MenuItem
        fields = ("id", "category", "name", "description", "price", "is_available", "sort_order")
        read_only_fields = ("id", "category")


class GroupSerializer(StrictModelSerializer):
    class Meta:
        model = ModifierGroup
        fields = ("id", "item", "name", "min_selections", "max_selections", "is_active")
        read_only_fields = ("id", "item")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        minimum = attrs.get("min_selections", getattr(self.instance, "min_selections", 0))
        maximum = attrs.get("max_selections", getattr(self.instance, "max_selections", 1))
        if maximum < 1 or minimum > maximum:
            raise serializers.ValidationError("Selection limits must satisfy 0 <= min <= max and max >= 1.")
        return attrs


class OptionSerializer(StrictModelSerializer):
    class Meta:
        model = ModifierOption
        fields = ("id", "group", "name", "price_delta", "is_available")
        read_only_fields = ("id", "group")


class PublicOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ModifierOption
        fields = ("id", "name", "price_delta")


class PublicGroupSerializer(serializers.ModelSerializer):
    options = PublicOptionSerializer(source="public_options", many=True, read_only=True)

    class Meta:
        model = ModifierGroup
        fields = ("id", "name", "min_selections", "max_selections", "options")


class PublicItemSerializer(serializers.ModelSerializer):
    modifier_groups = PublicGroupSerializer(source="public_groups", many=True, read_only=True)

    class Meta:
        model = MenuItem
        fields = ("id", "name", "description", "price", "sort_order", "modifier_groups")


class PublicCategorySerializer(serializers.ModelSerializer):
    items = PublicItemSerializer(source="public_items", many=True, read_only=True)

    class Meta:
        model = MenuCategory
        fields = ("id", "name", "sort_order", "items")


class PublicMenuSerializer(serializers.ModelSerializer):
    categories = PublicCategorySerializer(source="public_categories", many=True, read_only=True)

    class Meta:
        model = Menu
        fields = ("id", "food_truck", "name", "description", "categories")
