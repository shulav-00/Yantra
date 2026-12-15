from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiParameter, OpenApiTypes
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import IsFoodTruckOwner, IsPlatformAdmin
from .models import FoodTruck
from .serializers import FoodTruckSerializer, PublicFoodTruckSerializer, MembershipSerializer
from .services import create_truck, managed_trucks, update_truck, change_membership


class TruckPagination(PageNumberPagination):
    page_size = 50


class PublicTruckList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicFoodTruckSerializer
    pagination_class = TruckPagination
    queryset = FoodTruck.objects.filter(is_active=True).order_by("pk")


class PublicTruckDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicFoodTruckSerializer
    queryset = FoodTruck.objects.filter(is_active=True)


class ManagedTruckList(generics.ListCreateAPIView):
    permission_classes = [IsFoodTruckOwner]
    serializer_class = FoodTruckSerializer
    pagination_class = TruckPagination

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        return managed_trucks(self.request.user).order_by("pk")

    def perform_create(self, serializer):
        data = dict(serializer.validated_data)
        if not data.get("is_active", False):
            data["is_open"] = False
        try:
            serializer.instance = create_truck(actor=self.request.user, **data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc


class ManagedTruckDetail(generics.RetrieveUpdateAPIView):
    permission_classes = [IsFoodTruckOwner]
    serializer_class = FoodTruckSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        return managed_trucks(self.request.user)

    def perform_update(self, serializer):
        try:
            serializer.instance = update_truck(
                actor=self.request.user, truck=serializer.instance, **serializer.validated_data
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc


class TruckMembershipView(APIView):
    permission_classes = [IsPlatformAdmin]

    @extend_schema(responses=inline_serializer(name='TruckOwnerIds', fields={'owner_ids': serializers.ListField(child=serializers.IntegerField())}))
    def get(self, request, pk):
        truck = get_object_or_404(FoodTruck, pk=pk)
        return Response({"owner_ids": list(truck.memberships.order_by("user_id").values_list("user_id", flat=True))})

    @extend_schema(request=MembershipSerializer, responses={204: None})
    def post(self, request, pk):
        return self._change(request, pk, True)

    @extend_schema(request=MembershipSerializer, responses={204: None})
    def delete(self, request, pk):
        return self._change(request, pk, False)

    def _change(self, request, pk, add):
        truck = get_object_or_404(FoodTruck, pk=pk)
        serializer = MembershipSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            change_membership(actor=request.user, truck=truck, user=serializer.validated_data["user"], add=add)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)
