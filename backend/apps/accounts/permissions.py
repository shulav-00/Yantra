from rest_framework.permissions import BasePermission
from .roles import Role
from .services import has_role, is_platform_admin


class IsPlatformAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_platform_admin(request.user)


class IsCustomer(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, Role.CUSTOMER)


class IsFoodTruckOwner(BasePermission):
    """Role gate only. Resource ownership must also be checked by the domain."""
    def has_permission(self, request, view):
        return has_role(request.user, Role.FOOD_TRUCK_OWNER)
