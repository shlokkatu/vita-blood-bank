from django.db import models
from django.conf import settings
import secrets
import string

class CustomerSupportTicket(models.Model):
    CATEGORY_CHOICES = [
        ('REQUEST_RELATED', 'Blood Request Related'),
        ('TOKEN_RELATED', 'Reservation Token Related'),
        ('STOCK_INFORMATION', 'Blood Stock / Inventory Enquiry'),
        ('ACCOUNT_RELATED', 'Account & Profile Support'),
        ('GENERAL_ENQUIRY', 'General Enquiry'),
        ('COMPLAINT', 'Feedback / Complaint'),
    ]

    STATUS_CHOICES = [
        ('OPEN', 'Open (Awaiting Staff Response)'),
        ('IN_PROGRESS', 'Under Investigation'),
        ('RESOLVED', 'Resolved'),
        ('CLOSED', 'Closed'),
    ]

    ticket_id = models.CharField(max_length=20, unique=True, editable=False, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='support_tickets')
    subject = models.CharField(max_length=200)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='GENERAL_ENQUIRY')
    related_request_ref = models.CharField(max_length=30, blank=True, default='', help_text="Optional Request Reference (e.g. VBR-XXXXXX)")
    message = models.TextField(help_text="Detailed description of your issue or question")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN', db_index=True)
    
    admin_response = models.TextField(blank=True, default='', help_text="Official response from Vita Blood Bank care team")
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='handled_tickets'
    )
    responded_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Customer Support Ticket'
        verbose_name_plural = 'Customer Support Tickets'

    def __str__(self):
        return f"{self.ticket_id} - {self.subject} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        if not self.ticket_id:
            chars = string.ascii_uppercase + string.digits
            while True:
                code = 'TIC-' + ''.join(secrets.choice(chars) for _ in range(6))
                if not CustomerSupportTicket.objects.filter(ticket_id=code).exists():
                    self.ticket_id = code
                    break
        super().save(*args, **kwargs)

    @property
    def status_badge_class(self):
        mapping = {
            'OPEN': 'badge-warning',
            'IN_PROGRESS': 'badge-info',
            'RESOLVED': 'badge-success',
            'CLOSED': 'badge-secondary',
        }
        return mapping.get(self.status, 'badge-secondary')
