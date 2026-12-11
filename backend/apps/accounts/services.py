from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import transaction

from .roles import Role


def is_platform_admin(user):
    return bool(user.is_authenticated and user.is_active and user.is_superuser)


def has_role(user, role):
    role = Role(role)
    if not user.is_authenticated or not user.is_active:
        return False
    if role == Role.ADMIN:
        return is_platform_admin(user)
    return is_platform_admin(user) or user.groups.filter(name=role.value).exists()


@transaction.atomic
def register_customer(*, username, password, email=""):
    """Create an ordinary customer; callers must validate input first."""
    user = get_user_model().objects.create_user(
        username=username, email=email, password=password
    )
    group, _ = Group.objects.get_or_create(name=Role.CUSTOMER.value)
    user.groups.add(group)
    return user


@transaction.atomic
def assign_role(*, actor, user, role):
    """Only an active platform administrator may assign roles."""
    if not is_platform_admin(actor):
        raise PermissionDenied("Only platform administrators may assign roles.")
    role = Role(role)
    if role == Role.ADMIN:
        raise PermissionDenied("Provision administrators through createsuperuser.")
    group, _ = Group.objects.get_or_create(name=role.value)
    user.groups.add(group)


@transaction.atomic
def revoke_role(*, actor, user, role):
    if not is_platform_admin(actor):
        raise PermissionDenied("Only platform administrators may revoke roles.")
    role = Role(role)
    if role == Role.ADMIN:
        raise PermissionDenied("Administrator privileges are managed separately.")
    user.groups.remove(*Group.objects.filter(name=role.value))
