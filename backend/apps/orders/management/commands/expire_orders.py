from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.orders.models import Order
from apps.orders.services.order_service import expire_order


class Command(BaseCommand):
    help = "Expire unpaid orders; schedule periodically in production."

    def handle(self, *args, **options):
        ids = Order.objects.filter(status=Order.Status.PENDING_PAYMENT,
                                   expires_at__lte=timezone.now()).values_list("pk", flat=True)
        count = sum(expire_order(pk) for pk in ids.iterator(chunk_size=200))
        self.stdout.write(f"Expired {count} orders.")
