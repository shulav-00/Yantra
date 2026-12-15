from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiParameter, OpenApiTypes
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import IsPlatformAdmin
from apps.accounts.services import is_platform_admin
from apps.foodtrucks.services import managed_trucks
from .models import SubscriptionPlan, Subscription, UsageSession, BillingRecord
from .serializers import PlanSerializer, SubscribeSerializer, SubscriptionSerializer, UsageSerializer, BillingSerializer
from .services import subscribe, cancel


class SubscriptionPagination(PageNumberPagination):
    page_size = 50


def visible_subscriptions(user):
    if is_platform_admin(user):
        return Subscription.objects.all()
    return Subscription.objects.filter(Q(user=user) | Q(food_truck__in=managed_trucks(user)))


class PublicPlanList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PlanSerializer
    pagination_class = SubscriptionPagination
    queryset = SubscriptionPlan.objects.filter(is_active=True).order_by("pk")


class AdminPlanList(generics.ListCreateAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = PlanSerializer
    pagination_class = SubscriptionPagination
    queryset = SubscriptionPlan.objects.order_by("pk")


class AdminPlanDetail(generics.RetrieveUpdateAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = PlanSerializer
    queryset = SubscriptionPlan.objects.all()
    http_method_names = ["get", "patch", "head", "options"]

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        # Lock the plan against subscription creation while validating and updating.
        self.queryset = SubscriptionPlan.objects.select_for_update()
        return super().update(request, *args, **kwargs)


class SubscriptionList(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SubscriptionSerializer
    pagination_class = SubscriptionPagination

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        return visible_subscriptions(self.request.user).select_related("plan").order_by("-pk")

    @extend_schema(request=SubscribeSerializer, responses={200: SubscriptionSerializer, 201: SubscriptionSerializer})
    def create(self, request, *args, **kwargs):
        serializer = SubscribeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        truck = None
        user = None
        if "food_truck_id" in data:
            truck = get_object_or_404(managed_trucks(request.user), pk=data["food_truck_id"])
        elif "user_id" in data:
            users = get_user_model().objects.all()
            if not is_platform_admin(request.user):
                users = users.filter(pk=request.user.pk)
            user = get_object_or_404(users, pk=data["user_id"])
        else:
            user = request.user
        try:
            sub, created = subscribe(actor=request.user, plan_id=data["plan_id"], truck=truck, user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return Response(SubscriptionSerializer(sub).data, status=201 if created else 200)


class SubscriptionDetail(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SubscriptionSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        return visible_subscriptions(self.request.user)


class CancelSubscription(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=SubscriptionSerializer)
    def post(self, request, pk):
        sub = get_object_or_404(visible_subscriptions(request.user), pk=pk)
        try:
            sub = cancel(actor=request.user, subscription=sub)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return Response(SubscriptionSerializer(sub).data)


class UsageList(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UsageSerializer
    pagination_class = SubscriptionPagination

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        sub = get_object_or_404(visible_subscriptions(self.request.user), pk=self.kwargs["pk"])
        return sub.usage_sessions.order_by("-started_at")


class BillingList(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BillingSerializer
    pagination_class = SubscriptionPagination

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.serializer_class.Meta.model.objects.none()
        sub = get_object_or_404(visible_subscriptions(self.request.user), pk=self.kwargs["pk"])
        return BillingRecord.objects.filter(usage_session__subscription=sub).order_by("-pk")
