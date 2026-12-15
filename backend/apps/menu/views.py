from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from apps.accounts.permissions import IsFoodTruckOwner
from apps.foodtrucks.services import managed_trucks
from .models import Menu, MenuCategory, MenuItem, ModifierGroup, ModifierOption
from .serializers import (
    MenuSerializer, CategorySerializer, ItemSerializer, GroupSerializer,
    OptionSerializer, PublicMenuSerializer,
)
from .services import create_resource, update_resource, public_menus


class MenuPagination(PageNumberPagination):
    page_size = 20


class PublicMenuList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicMenuSerializer
    pagination_class = MenuPagination

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        return public_menus().filter(food_truck_id=self.kwargs["truck_id"])


class PublicMenuDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicMenuSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        return public_menus()


class ManagedList(generics.ListCreateAPIView):
    permission_classes = [IsFoodTruckOwner]
    pagination_class = MenuPagination
    parent_model = None
    parent_field = None
    parent_lookup = None

    def get_parent(self):
        trucks = managed_trucks(self.request.user)
        if self.parent_model is None:
            return get_object_or_404(trucks, pk=self.kwargs["parent_id"])
        return get_object_or_404(
            self.parent_model.objects.filter(**{self.parent_lookup: trucks}),
            pk=self.kwargs["parent_id"],
        )

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        return self.serializer_class.Meta.model.objects.filter(**{self.parent_field: self.get_parent()}).order_by("pk")

    def perform_create(self, serializer):
        create_resource(actor=self.request.user, parent=self.get_parent(), serializer=serializer, parent_field=self.parent_field)


class ManagedDetail(generics.RetrieveUpdateAPIView):
    permission_classes = [IsFoodTruckOwner]
    http_method_names = ["get", "patch", "head", "options"]
    truck_lookup = None

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        return self.serializer_class.Meta.model.objects.filter(**{self.truck_lookup: managed_trucks(self.request.user)})

    def perform_update(self, serializer):
        update_resource(actor=self.request.user, serializer=serializer)


class MenuList(ManagedList):
    serializer_class = MenuSerializer
    parent_field = "food_truck"


class MenuDetail(ManagedDetail):
    serializer_class = MenuSerializer
    truck_lookup = "food_truck__in"


class CategoryList(ManagedList):
    serializer_class = CategorySerializer
    parent_model = Menu
    parent_field = "menu"
    parent_lookup = "food_truck__in"


class CategoryDetail(ManagedDetail):
    serializer_class = CategorySerializer
    truck_lookup = "menu__food_truck__in"


class ItemList(ManagedList):
    serializer_class = ItemSerializer
    parent_model = MenuCategory
    parent_field = "category"
    parent_lookup = "menu__food_truck__in"


class ItemDetail(ManagedDetail):
    serializer_class = ItemSerializer
    truck_lookup = "category__menu__food_truck__in"


class GroupList(ManagedList):
    serializer_class = GroupSerializer
    parent_model = MenuItem
    parent_field = "item"
    parent_lookup = "category__menu__food_truck__in"


class GroupDetail(ManagedDetail):
    serializer_class = GroupSerializer
    truck_lookup = "item__category__menu__food_truck__in"


class OptionList(ManagedList):
    serializer_class = OptionSerializer
    parent_model = ModifierGroup
    parent_field = "group"
    parent_lookup = "item__category__menu__food_truck__in"


class OptionDetail(ManagedDetail):
    serializer_class = OptionSerializer
    truck_lookup = "group__item__category__menu__food_truck__in"
