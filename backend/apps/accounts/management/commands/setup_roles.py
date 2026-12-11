from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from apps.accounts.roles import Role


class Command(BaseCommand):
    help = "Create the standard Yantra role groups (safe to repeat)."

    def handle(self, *args, **options):
        for role in Role:
            if role != Role.ADMIN:
                Group.objects.get_or_create(name=role.value)
        self.stdout.write(self.style.SUCCESS(
            "Customer and Food Truck Owner groups ready; Admin uses superuser status."
        ))
