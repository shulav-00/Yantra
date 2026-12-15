import hashlib
import secrets
from collections import Counter
from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotAuthenticated, NotFound, PermissionDenied, ValidationError
from apps.accounts.roles import Role
from apps.accounts.services import has_role, is_platform_admin
from apps.foodtrucks.models import FoodTruck
from apps.menu.models import MenuItem, ModifierGroup, ModifierOption
from .models import Cart, CartItem, CartItemOption, GuestSession

MAX_LINES = 100
MAX_OPTIONS = 50


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_guest():
    token = secrets.token_urlsafe(32)
    GuestSession.objects.create(token_hash=token_hash(token),
                                expires_at=timezone.now() + timedelta(days=7))
    return token


def guest_session(token, lock=False):
    if not token or len(token) > 128:
        raise NotAuthenticated("Valid guest token required.")
    qs = GuestSession.objects
    if lock:
        qs = qs.select_for_update()
    session = qs.filter(token_hash=token_hash(token), revoked_at__isnull=True,
                        expires_at__gt=timezone.now()).first()
    if session is None:
        raise NotAuthenticated("Invalid or expired guest token.")
    return session


def identity(request, lock=False):
    if request.user.is_authenticated:
        if not has_role(request.user, Role.CUSTOMER):
            raise PermissionDenied("Customer role required.")
        user = request.user
        if lock:
            user = type(user).objects.select_for_update().get(pk=user.pk)
        return {"user": user}
    return {"guest_session": guest_session(request.headers.get("X-Guest-Token"), lock=lock)}


def scoped_carts(request):
    # Administrators have explicit read-only oversight through a separate endpoint.
    return Cart.objects.filter(**identity(request))


def locked_cart(request, pk):
    owner = identity(request, lock=True)
    cart = Cart.objects.select_for_update().filter(pk=pk, status=Cart.Status.ACTIVE, **owner).first()
    if cart is None:
        raise NotFound("Active cart not found.")
    return cart


def ensure_truck(truck):
    if not truck.is_active or not truck.is_open:
        raise ValidationError("This food truck is not accepting orders.")


@transaction.atomic
def get_or_create_cart(request, truck_id):
    owner = identity(request, lock=True)
    truck = FoodTruck.objects.select_for_update().filter(pk=truck_id, is_active=True).first()
    if truck is None:
        raise NotFound("Food truck not found.")
    ensure_truck(truck)
    return Cart.objects.get_or_create(food_truck=truck, status=Cart.Status.ACTIVE, **owner)


def validate_selection(cart, item_id, option_ids):
    ensure_truck(cart.food_truck)
    item = MenuItem.objects.filter(
        pk=item_id, is_available=True, category__is_active=True,
        category__menu__is_active=True, category__menu__food_truck_id=cart.food_truck_id
    ).first()
    if item is None:
        raise ValidationError("Menu item is unavailable or belongs to another truck.")
    if len(option_ids) > MAX_OPTIONS or len(set(option_ids)) != len(option_ids):
        raise ValidationError("Invalid or duplicate modifier selections.")
    groups = list(ModifierGroup.objects.filter(item=item, is_active=True))
    options = list(ModifierOption.objects.filter(pk__in=option_ids, group__in=groups, is_available=True))
    if len(options) != len(option_ids):
        raise ValidationError("One or more modifiers are unavailable or invalid for this item.")
    counts = Counter(option.group_id for option in options)
    for group in groups:
        if not group.min_selections <= counts[group.pk] <= group.max_selections:
            raise ValidationError({"options": f"Invalid selection count for {group.name}."})
    return item, options


def write_options(line, options):
    line.selections.all().delete()
    CartItemOption.objects.bulk_create([CartItemOption(cart_item=line, option=o) for o in options])


@transaction.atomic
def add_item(request, cart_id, *, menu_item_id, quantity, option_ids, special_instructions=""):
    cart = locked_cart(request, cart_id)
    cart.food_truck = FoodTruck.objects.select_for_update().get(pk=cart.food_truck_id)
    if cart.items.count() >= MAX_LINES:
        raise ValidationError("Cart line limit reached.")
    item, options = validate_selection(cart, menu_item_id, option_ids)
    line = CartItem.objects.create(cart=cart, menu_item=item, quantity=quantity,
                                   special_instructions=special_instructions)
    write_options(line, options)
    cart.save(update_fields=["updated_at"])
    return line


@transaction.atomic
def update_item(request, cart_id, line_id, **data):
    cart = locked_cart(request, cart_id)
    cart.food_truck = FoodTruck.objects.select_for_update().get(pk=cart.food_truck_id)
    line = cart.items.filter(pk=line_id).first()
    if line is None:
        raise NotFound("Cart item not found.")
    option_ids = data.get("option_ids", list(line.options.values_list("pk", flat=True)))
    _, options = validate_selection(cart, line.menu_item_id, option_ids)
    for field in ("quantity", "special_instructions"):
        if field in data:
            setattr(line, field, data[field])
    line.save(update_fields=["quantity", "special_instructions"])
    write_options(line, options)
    cart.save(update_fields=["updated_at"])
    return line


@transaction.atomic
def remove_item(request, cart_id, line_id):
    cart = locked_cart(request, cart_id)
    deleted, _ = cart.items.filter(pk=line_id).delete()
    if not deleted:
        raise NotFound("Cart item not found.")
    cart.save(update_fields=["updated_at"])


@transaction.atomic
def clear_cart(request, cart_id):
    cart = locked_cart(request, cart_id)
    cart.items.all().delete()
    cart.save(update_fields=["updated_at"])


def line_price(line):
    return line.menu_item.price + sum((o.price_delta for o in line.options.all()), Decimal("0.00"))


def quote_cart(cart):
    """Live indicative quote; checkout must lock catalogue and snapshot prices again."""
    rows = []
    total = Decimal("0.00")
    valid = cart.status == Cart.Status.ACTIVE and cart.items.exists()
    for line in cart.items.select_related("menu_item").prefetch_related("options"):
        unit = line_price(line)
        error = None
        try:
            validate_selection(cart, line.menu_item_id, [o.pk for o in line.options.all()])
        except ValidationError as exc:
            error = exc.detail
            valid = False
        total += unit * line.quantity
        rows.append({"line": line, "unit_price": unit, "line_total": unit * line.quantity, "error": error})
    return rows, total, valid


@transaction.atomic
def merge_guest(request, token):
    if not request.user.is_authenticated or not has_role(request.user, Role.CUSTOMER):
        raise PermissionDenied("Authenticated customer required.")
    # Stable lock ordering: account then guest session then carts by primary key.
    user = identity(request, lock=True)["user"]
    session = guest_session(token, lock=True)
    sources = list(Cart.objects.select_for_update().filter(guest_session=session, status=Cart.Status.ACTIVE).order_by("pk"))
    result = []
    for source in sources:
        target, _ = Cart.objects.get_or_create(user=user, food_truck=source.food_truck,
                                               status=Cart.Status.ACTIVE)
        target = Cart.objects.select_for_update().get(pk=target.pk)
        if target.items.count() + source.items.count() > MAX_LINES:
            raise ValidationError("Merged cart would exceed line limit.")
        # Reject the entire merge if any guest selection is no longer valid.
        for line in source.items.all():
            validate_selection(source, line.menu_item_id, list(line.options.values_list("pk", flat=True)))
        source.items.update(cart=target)
        source.status = Cart.Status.MERGED
        source.save(update_fields=["status", "updated_at"])
        target.save(update_fields=["updated_at"])
        result.append(target.pk)
    session.revoked_at = timezone.now()
    session.save(update_fields=["revoked_at"])
    return result
