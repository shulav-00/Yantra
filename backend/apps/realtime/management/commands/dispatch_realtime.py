import time
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from apps.realtime.dispatcher import publish_batch


class Command(BaseCommand):
    help = "Dispatch committed order events to the shared Redis channel layer."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        if not settings.REDIS_URL:
            raise CommandError("A shared Redis channel layer is required for this worker.")
        while True:
            try:
                count = publish_batch()
            except Exception:
                self.stderr.write("Realtime delivery failed; unpublished events remain retryable.")
                if options["once"]:
                    raise CommandError("Realtime dispatch failed.") from None
                time.sleep(2)
                continue
            if options["once"]:
                self.stdout.write(f"Processed {count} events.")
                return
            if count < 100:
                time.sleep(0.5)
