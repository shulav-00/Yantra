from django.contrib.auth.models import AnonymousUser
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema
from apps.orders.permissions import customer_order
from apps.foodtrucks.services import managed_trucks
from .tickets import issue, TTL


class BrowserTicketInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["order", "truck"])
    resource_id = serializers.CharField(max_length=36)

    def validate(self, attrs):
        from uuid import UUID
        try:
            if attrs["kind"] == "order":
                attrs["resource_id"] = UUID(attrs["resource_id"])
            else:
                attrs["resource_id"] = int(attrs["resource_id"])
                if not 0 < attrs["resource_id"] <= 9223372036854775807:
                    raise ValueError()
        except (ValueError, TypeError):
            raise serializers.ValidationError("Invalid resource ID.")
        return attrs


class BrowserTicketOutput(serializers.Serializer):
    ticket = serializers.CharField()
    expires_in = serializers.IntegerField()


class BrowserTicketView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "realtime_ticket"

    @extend_schema(request=BrowserTicketInput, responses={201: BrowserTicketOutput},
                   description="One-use WebSocket ticket. JWT or guest order token; resource-scoped.")
    def post(self, request):
        serializer = BrowserTicketInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        kind, pk = serializer.validated_data["kind"], serializer.validated_data["resource_id"]
        if kind == "truck":
            if not request.user.is_authenticated or not managed_trucks(request.user).filter(pk=pk).exists():
                raise NotFound()
        else:
            customer_order(request, pk)
        if request.user.is_authenticated:
            headers = [["authorization", request.headers.get("Authorization", "")]]
        else:
            headers = [["x-order-token", request.headers.get("X-Order-Token", "")]]
        response = Response({"ticket": issue(kind, pk, headers), "expires_in": TTL}, status=201)
        response["Cache-Control"] = "no-store"
        return response
