from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Menu(models.Model):
    food_truck = models.ForeignKey("foodtrucks.FoodTruck", on_delete=models.PROTECT, related_name="menus")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_menus")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class MenuCategory(models.Model):
    menu = models.ForeignKey(Menu, on_delete=models.PROTECT, related_name="categories")
    name = models.CharField(max_length=150)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "pk"]


class MenuItem(models.Model):
    category = models.ForeignKey(MenuCategory, on_delete=models.PROTECT, related_name="items")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    is_available = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "pk"]
        constraints = [models.CheckConstraint(condition=models.Q(price__gte=0), name="menu_item_nonnegative_price")]


class ModifierGroup(models.Model):
    item = models.ForeignKey(MenuItem, on_delete=models.PROTECT, related_name="modifier_groups")
    name = models.CharField(max_length=150)
    min_selections = models.PositiveIntegerField(default=0)
    max_selections = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(max_selections__gte=models.F("min_selections")), name="modifier_valid_selection_range"),
            models.CheckConstraint(condition=models.Q(max_selections__gte=1), name="modifier_positive_max"),
        ]


class ModifierOption(models.Model):
    group = models.ForeignKey(ModifierGroup, on_delete=models.PROTECT, related_name="options")
    name = models.CharField(max_length=150)
    price_delta = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"), validators=[MinValueValidator(Decimal("0"))])
    is_available = models.BooleanField(default=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(price_delta__gte=0), name="modifier_nonnegative_price")]
