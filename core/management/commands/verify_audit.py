from django.core.management.base import BaseCommand, CommandError

from core.audit import verify_chain
from core.models import AuditLog


class Command(BaseCommand):
    help = "Check the audit log hash chain. Fails if any entry was edited or deleted."

    def handle(self, *args, **options):
        count = AuditLog.objects.count()
        if not verify_chain():
            raise CommandError(f"Audit log check FAILED: the chain is broken ({count} entries).")
        self.stdout.write(f"Audit log OK: {count} entries, chain intact.")
