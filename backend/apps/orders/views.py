from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import IsFoodTruckOwner, IsPlatformAdmin, IsCustomer
from apps.foodtrucks.services import managed_trucks
from .models import Order
from .permissions import customer_order, customer_orders, managed_orders
from .serializers import OrderSerializer, CheckoutSerializer, ActionSerializer, CancelSerializer
from .services.checkout_service import checkout
from .services.order_service import owner_action
from .services.cancellation_service import request_cancellation


class OrderPagination(PageNumberPagination):
    page_size = 20


class Checkout(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order, token, created = checkout(request, **serializer.validated_data)
        data = dict(OrderSerializer(order).data)
        if token:
            data["guest_order_token"] = token
        response = Response(data, status=201 if created else 200)
        response["Cache-Control"] = "no-store"
        return response


class CustomerList(generics.ListAPIView):
    permission_classes = [IsCustomer]
    serializer_class = OrderSerializer
    pagination_class = OrderPagination

    def get_queryset(self):
        return customer_orders(self.request.user).order_by("-created_at").prefetch_related("items__options", "history")


class CustomerDetail(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        response = Response(OrderSerializer(customer_order(request, pk)).data)
        response["Cache-Control"] = "no-store"
        return response


class CustomerCancel(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(OrderSerializer(request_cancellation(request, pk, **serializer.validated_data)).data)


class ManagedList(generics.ListAPIView):
    permission_classes = [IsFoodTruckOwner]
    serializer_class = OrderSerializer
    pagination_class = OrderPagination

    def get_queryset(self):
        truck = get_object_or_404(managed_trucks(self.request.user), pk=self.kwargs["truck_id"])
        qs = managed_orders(self.request.user).filter(food_truck=truck)
        status = self.request.query_params.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs.order_by("-created_at").prefetch_related("items__options", "history")


class ManagedDetail(generics.RetrieveAPIView):
    permission_classes = [IsFoodTruckOwner]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return managed_orders(self.request.user)


class ManagedAction(APIView):
    permission_classes = [IsFoodTruckOwner]

    def post(self, request, pk, action):
        serializer = ActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(OrderSerializer(owner_action(actor=request.user, order_id=pk, action=action,
                                                    **serializer.validated_data)).data)


class AdminList(generics.ListAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = OrderSerializer
    pagination_class = OrderPagination
    queryset = Order.objects.order_by("-created_at").prefetch_related("items__options", "history")
