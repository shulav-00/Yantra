import stripe
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import IsPlatformAdmin, IsFoodTruckOwner
from apps.foodtrucks.services import managed_trucks
from apps.foodtrucks.models import FoodTruck
from apps.orders.permissions import customer_order
from .models import Payment, Invoice, PaymentAccount
from .serializers import AccountInput, AccountSerializer, InvoiceSerializer, PaymentSerializer
from .services import register_account, reserve_order_payment, reserve_invoice_payment, initiate, create_invoice, process_event
from .providers.factory import get_provider
from .providers.stripe_provider import ProviderUnavailable


def provider_response(payment):
    try:
        data = initiate(payment)
    except stripe.StripeError as exc:
        raise ProviderUnavailable() from exc
    response = Response(data)
    response["Cache-Control"] = "no-store"
    return response


class OrderPayment(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        order = customer_order(request, pk)
        return provider_response(reserve_order_payment(order.pk))

    def get(self, request, pk):
        order = customer_order(request, pk)
        return Response(PaymentSerializer(get_object_or_404(Payment, order=order)).data)


class AccountView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, truck_id):
        truck = get_object_or_404(FoodTruck, pk=truck_id)
        serializer = AccountInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        account_id = serializer.validated_data["account_id"]
        if PaymentAccount.objects.filter(provider_account_id=account_id).exclude(food_truck=truck).exists():
            from rest_framework.exceptions import ValidationError
            raise ValidationError("Account already assigned.")
        try:
            account = register_account(request.user, truck, account_id)
        except stripe.StripeError as exc:
            raise ProviderUnavailable() from exc
        return Response(AccountSerializer(account).data)


class InvoicePagination(PageNumberPagination):
    page_size = 20


class InvoiceList(generics.ListAPIView):
    permission_classes = [IsFoodTruckOwner]
    serializer_class = InvoiceSerializer
    pagination_class = InvoicePagination

    def get_queryset(self):
        return Invoice.objects.filter(food_truck__in=managed_trucks(self.request.user)).order_by("-created_at").prefetch_related("items")


class GenerateInvoice(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, truck_id):
        truck = get_object_or_404(FoodTruck, pk=truck_id)
        return Response(InvoiceSerializer(create_invoice(request.user, truck)).data, status=201)


class InvoicePayment(APIView):
    permission_classes = [IsFoodTruckOwner]

    def post(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk, food_truck__in=managed_trucks(request.user))
        return provider_response(reserve_invoice_payment(request.user, invoice.pk))

    def get(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk, food_truck__in=managed_trucks(request.user))
        return Response(PaymentSerializer(get_object_or_404(Payment, invoice=invoice)).data)


class StripeWebhook(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    connect = False

    def post(self, request):
        event = get_provider().verify_event(request.body, request.headers.get("Stripe-Signature", ""), connect=self.connect)
        process_event(event)
        return Response({"received": True})


class ConnectWebhook(StripeWebhook):
    connect = True
