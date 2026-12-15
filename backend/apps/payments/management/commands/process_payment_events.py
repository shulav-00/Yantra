from django.core.management.base import BaseCommand, CommandError
from apps.orders.models import OrderEvent
from apps.payments.models import Refund
from apps.payments.services import process_order_event, process_refund


class Command(BaseCommand):
    help = "Process cancellation/refund events and reconcile refunds in test mode. Run one worker."

    def handle(self, *args, **options):
        failures = 0
        events = OrderEvent.objects.filter(kind__in=["order.refund_requested", "order.payment_cancel_requested"],
            paymenteventreceipt__isnull=True).order_by("created_at", "pk")
        for event in events.iterator(chunk_size=100):
            try:
                process_order_event(event)
            except Exception:
                failures += 1
                self.stderr.write(f"Payment event {event.pk} requires retry or review.")
        for refund in Refund.objects.exclude(status__in=["succeeded", "failed", "canceled"]).iterator(chunk_size=100):
            try:
                process_refund(refund)
            except Exception:
                failures += 1
                self.stderr.write(f"Refund {refund.pk} requires retry or review.")
        if failures:
            raise CommandError(f"{failures} payment operations require attention.")
