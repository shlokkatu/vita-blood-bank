from django.core.management.base import BaseCommand
from apps.blood_bank.models import BloodInventory, BloodRequest, Reservation, BloodIssueRecord, StockAuditLog
from apps.support.models import CustomerSupportTicket
from apps.notifications.models import Notification

class Command(BaseCommand):
    help = "Clears all demonstration requests, reservations, issue records and resets inventory to clean unconfigured state."

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING("Clearing Vita Blood Bank Demonstration Data..."))

        BloodIssueRecord.objects.all().delete()
        Reservation.objects.all().delete()
        BloodRequest.objects.all().delete()
        StockAuditLog.objects.all().delete()
        CustomerSupportTicket.objects.all().delete()
        Notification.objects.all().delete()

        # Reset inventory to Not Updated
        for inv in BloodInventory.objects.all():
            inv.physical_units = 0
            inv.configured_capacity = 20
            inv.is_configured = False
            inv.last_updated_by = None
            inv.save()

        self.stdout.write(self.style.SUCCESS("All demonstration activity wiped. Inventories reset to 'Not Updated' fresh state."))
