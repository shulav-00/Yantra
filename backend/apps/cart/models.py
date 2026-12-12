from django.conf import settings
from django.db import models
from django.db.models import Q


class GuestSession(models.Model):
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)


class Cart(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        MERGED = "merged", "Merged"
        EXPIRED = "expired", "Expired"
        CONVERTED = "converted", "Converted"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                             on_delete=models.CASCADE, related_name="carts")
    guest_session = models.ForeignKey(GuestSession, null=True, blank=True,
                                      on_delete=models.CASCADE, related_name="carts")
    food_truck = models.ForeignKey("foodtrucks.FoodTruck", on_delete=models.PROTECT, related_name="carts")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(user__isnull=False, guest_session__isnull=True) |
                           Q(user__isnull=True, guest_session__isnull=False)),
                name="cart_exactly_one_identity"),
            models.UniqueConstraint(fields=["user", "food_truck"],
                                    condition=Q(status="active", user__isnull=False),
                                    name="cart_one_active_per_user_truck"),
            models.UniqueConstraint(fields=["guest_session", "food_truck"],
                                    condition=Q(status="active", guest_session__isnull=False),
                                    name="cart_one_active_per_guest_truck"),
        ]


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    menu_item = models.ForeignKey("menu.MenuItem", on_delete=models.PROTECT, related_name="cart_items")
    quantity = models.PositiveIntegerField(default=1)
    special_instructions = models.CharField(max_length=500, blank=True)
    options = models.ManyToManyField("menu.ModifierOption", through="CartItemOption", related_name="cart_items")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]
        constraints = [models.CheckConstraint(condition=Q(quantity__gte=1, quantity__lte=99),
                                              name="cart_item_valid_quantity")]


class CartItemOption(models.Model):
    cart_item = models.ForeignKey(CartItem, on_delete=models.CASCADE, related_name="selections")
    option = models.ForeignKey("menu.ModifierOption", on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["cart_item", "option"], name="cart_unique_option")]
