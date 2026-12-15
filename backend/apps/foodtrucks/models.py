from django.conf import settings
from django.db import models


class FoodTruck(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=250, blank=True)
    is_active = models.BooleanField(default=False)
    is_open = models.BooleanField(default=False)
    auto_accept_orders = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="created_food_trucks",
    )
    owners = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="FoodTruckMembership",
        related_name="owned_food_trucks",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class FoodTruckMembership(models.Model):
    food_truck = models.ForeignKey(FoodTruck, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="food_truck_memberships")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["food_truck", "user"], name="unique_food_truck_owner"),
        ]
