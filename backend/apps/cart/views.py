from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from apps.accounts.permissions import IsPlatformAdmin
from .models import Cart
from .serializers import (CartSerializer, CartItemSerializer, CreateCartSerializer,
                          AddItemSerializer, UpdateItemSerializer, MergeSerializer)
from .services import (create_guest, scoped_carts, get_or_create_cart, add_item,
                       update_item, remove_item, clear_cart, merge_guest)


class CartPagination(PageNumberPagination):
    page_size = 20


class GuestCreate(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "guest_cart"

    def post(self, request):
        response = Response({"guest_token": create_guest(), "expires_in_days": 7},
                            status=status.HTTP_201_CREATED)
        response["Cache-Control"] = "no-store"
        return response


class CartList(generics.ListCreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = CartSerializer
    pagination_class = CartPagination

    def get_queryset(self):
        return scoped_carts(self.request).filter(status=Cart.Status.ACTIVE).order_by("pk")

    def create(self, request, *args, **kwargs):
        serializer = CreateCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart, created = get_or_create_cart(request, truck_id=serializer.validated_data["food_truck_id"])
        return Response(CartSerializer(cart).data, status=201 if created else 200)


class CartDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = CartSerializer

    def get_queryset(self):
        return scoped_carts(self.request).filter(status=Cart.Status.ACTIVE)


class CartItems(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        serializer = AddItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        line = add_item(request, pk, **serializer.validated_data)
        return Response(CartItemSerializer(line).data, status=201)

    def delete(self, request, pk):
        clear_cart(request, pk)
        return Response(status=204)


class CartItemDetail(APIView):
    permission_classes = [AllowAny]

    def patch(self, request, pk, line_id):
        serializer = UpdateItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        line = update_item(request, pk, line_id, **serializer.validated_data)
        return Response(CartItemSerializer(line).data)

    def delete(self, request, pk, line_id):
        remove_item(request, pk, line_id)
        return Response(status=204)


class MergeCart(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = MergeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"cart_ids": merge_guest(request, serializer.validated_data["guest_token"])})


class AdminCartList(generics.ListAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = CartSerializer
    pagination_class = CartPagination
    queryset = Cart.objects.order_by("pk")
