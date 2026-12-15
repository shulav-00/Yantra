from rest_framework import serializers
from .models import Payment, PaymentAccount, Invoice, InvoiceItem, Refund


class AccountInput(serializers.Serializer):
    account_id = serializers.RegexField(r"^acct_[A-Za-z0-9]+$", max_length=100)


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentAccount
        fields = ("food_truck", "provider_account_id", "charges_enabled", "payouts_enabled")
        read_only_fields = fields


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ("billing_record", "amount")


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True, read_only=True)
    class Meta:
        model = Invoice
        fields = ("id", "food_truck", "total", "currency", "paid_at", "created_at", "items")
        read_only_fields = fields


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = ("amount", "status")


class PaymentSerializer(serializers.ModelSerializer):
    refund = RefundSerializer(read_only=True)
    class Meta:
        model = Payment
        fields = ("id", "order", "invoice", "amount", "currency", "status", "refund", "created_at")
        read_only_fields = fields


class PaymentIntentSerializer(serializers.Serializer):
    payment_id = serializers.UUIDField()
    client_secret = serializers.CharField()
    connected_account = serializers.CharField(allow_null=True)
