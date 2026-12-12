from django.db import models
from django.conf import settings
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
import secrets
import string

BLOOD_GROUP_CHOICES = [
    ('A+', 'A Positive (A+)'),
    ('A-', 'A Negative (A-)'),
    ('B+', 'B Positive (B+)'),
    ('B-', 'B Negative (B-)'),
    ('AB+', 'AB Positive (AB+)'),
    ('AB-', 'AB Negative (AB-)'),
    ('O+', 'O Positive (O+)'),
    ('O-', 'O Negative (O-)'),
]

BLOOD_GROUP_KEYS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']


class BloodInventory(models.Model):
    blood_group = models.CharField(max_length=5, choices=BLOOD_GROUP_CHOICES, unique=True)
    physical_units = models.PositiveIntegerField(default=0, help_text="Total physical units currently held in cold storage")
    configured_capacity = models.PositiveIntegerField(default=20, help_text="Maximum designated storage capacity for this group")
    is_configured = models.BooleanField(default=False, help_text="Whether stock has been actively configured by admin")
    last_updated_at = models.DateTimeField(auto_now=True)
    last_updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_inventories'
    )

    class Meta:
        ordering = ['blood_group']
        verbose_name = 'Blood Inventory Item'
        verbose_name_plural = 'Blood Inventory'

    def __str__(self):
        return f"{self.blood_group} - Physical: {self.physical_units} units"

    @property
    def active_reserved_units(self):
        """
        Total quantity currently allocated to active reservations that have not yet been issued or expired.
        """
        now = timezone.now()
        active_reservations = self.reservations_for_group.filter(
            status__in=['ACTIVE', 'CHECKED_IN'],
            expires_at__gt=now
        )
        return sum(res.units_reserved for res in active_reservations)

    @property
    def available_units(self):
        """
        Available Units = Physical Units On Hand - Active Reserved Units
        Guaranteed non-negative.
        """
        available = self.physical_units - self.active_reserved_units
        return max(0, available)

    @property
    def stock_percentage(self):
        """
        Available Stock Percentage = (Available Units / Configured Capacity) * 100
        """
        if not self.is_configured or self.configured_capacity == 0:
            return 0.0
        pct = (self.available_units / self.configured_capacity) * 100.0
        return min(100.0, round(pct, 1))

    @property
    def status_label(self):
        if not self.is_configured:
            return "Not Updated"
        if self.available_units == 0:
            return "Out of Stock"
        pct = self.stock_percentage
        if pct < 25:
            return "Critical Low"
        elif pct < 50:
            return "Moderate"
        else:
            return "Sufficient"

    @property
    def status_badge_class(self):
        if not self.is_configured:
            return "badge-secondary"
        if self.available_units == 0:
            return "badge-danger"
        pct = self.stock_percentage
        if pct < 25:
            return "badge-danger"
        elif pct < 50:
            return "badge-warning"
        else:
            return "badge-success"


class BloodRequest(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending Initial Review'),
        ('UNDER_REVIEW', 'Under Clinical Review'),
        ('ACCEPTED_RESERVED', 'Accepted & Stock Reserved'),
        ('CONTACTED', 'Contacted Requester'),
        ('REJECTED', 'Rejected'),
        ('CANCELLED', 'Cancelled by User/Admin'),
        ('EXPIRED', 'Reservation Expired'),
        ('CHECKED_IN', 'Checked-In at Blood Bank'),
        ('ISSUED', 'Blood Issued Successfully'),
        ('CLOSED', 'Request Closed'),
    ]

    URGENCY_CHOICES = [
        ('CRITICAL', 'Emergency / Critical (Immediate)'),
        ('URGENT', 'Urgent (Within 12 Hours)'),
        ('ROUTINE', 'Routine (Within 24-48 Hours)'),
    ]

    RELATION_CHOICES = [
        ('SELF', 'Self (Patient)'),
        ('PARENT', 'Parent'),
        ('CHILD', 'Child'),
        ('SPOUSE', 'Spouse'),
        ('SIBLING', 'Sibling'),
        ('RELATIVE', 'Relative'),
        ('FRIEND', 'Friend / Colleague'),
        ('DOCTOR_HOSPITAL', 'Hospital Staff / Attendant'),
        ('OTHER', 'Other'),
    ]

    reference = models.CharField(max_length=20, unique=True, editable=False, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blood_requests')
    requester_name = models.CharField(max_length=150)
    contact_number = models.CharField(max_length=20)
    patient_name = models.CharField(max_length=150)
    relationship_to_patient = models.CharField(max_length=50, choices=RELATION_CHOICES, default='SELF')
    blood_group = models.CharField(max_length=5, choices=BLOOD_GROUP_CHOICES)
    units_requested = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="Number of units required (standard 1-10)"
    )
    hospital_name = models.CharField(max_length=200, help_text="Hospital / Clinical facility where patient is admitted")
    city_location = models.CharField(max_length=150, help_text="City / District")
    urgency = models.CharField(max_length=20, choices=URGENCY_CHOICES, default='ROUTINE')
    message = models.TextField(blank=True, default='', help_text="Optional remarks or case details")
    prescription_acknowledged = models.BooleanField(
        default=False,
        help_text="I confirm I possess the original doctor prescription and will present it at blood collection"
    )
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='PENDING', db_index=True)
    admin_notes = models.TextField(blank=True, default='', help_text="Internal notes or staff remarks")
    rejection_reason = models.TextField(blank=True, default='', help_text="Reason for rejection communicated to requester")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Blood Request'
        verbose_name_plural = 'Blood Requests'

    def __str__(self):
        return f"{self.reference} - {self.blood_group} ({self.units_requested}U) by {self.requester_name}"

    def save(self, *args, **kwargs):
        if not self.reference:
            # Generate unique reference like VBR-8K49F2
            chars = string.ascii_uppercase + string.digits
            while True:
                code = 'VBR-' + ''.join(secrets.choice(chars) for _ in range(6))
                if not BloodRequest.objects.filter(reference=code).exists():
                    self.reference = code
                    break
        super().save(*args, **kwargs)

    @property
    def status_badge_class(self):
        mapping = {
            'PENDING': 'badge-warning',
            'UNDER_REVIEW': 'badge-info',
            'ACCEPTED_RESERVED': 'badge-success',
            'CONTACTED': 'badge-info',
            'REJECTED': 'badge-danger',
            'CANCELLED': 'badge-secondary',
            'EXPIRED': 'badge-dark',
            'CHECKED_IN': 'badge-primary',
            'ISSUED': 'badge-success',
            'CLOSED': 'badge-secondary',
        }
        return mapping.get(self.status, 'badge-secondary')


class Reservation(models.Model):
    STATUS_CHOICES = [
        ('ACTIVE', 'Active & Stock Reserved'),
        ('CHECKED_IN', 'Checked-In at Blood Bank'),
        ('CONSUMED_ISSUED', 'Issued & Token Consumed'),
        ('EXPIRED', 'Reservation Expired'),
        ('CANCELLED', 'Reservation Cancelled'),
    ]

    request = models.OneToOneField(BloodRequest, on_delete=models.CASCADE, related_name='reservation')
    inventory = models.ForeignKey(
        BloodInventory,
        on_delete=models.PROTECT,
        related_name='reservations_for_group',
        help_text="Stock category linked to this reservation"
    )
    token = models.CharField(max_length=24, unique=True, db_index=True, help_text="Unique cryptographic collection token")
    units_reserved = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='ACTIVE', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(help_text="Collection deadline")
    
    verified_at = models.DateTimeField(null=True, blank=True, help_text="Checked in verification timestamp")
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_reservations'
    )

    issued_at = models.DateTimeField(null=True, blank=True, help_text="Actual issue timestamp")
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='issued_reservations'
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Stock Reservation'
        verbose_name_plural = 'Stock Reservations'

    def __str__(self):
        return f"Token: {self.token} - {self.units_reserved}U of {self.request.blood_group} ({self.get_status_display()})"

    @staticmethod
    def generate_unique_token():
        """
        Generates unpredictable token in format: VB-8K92-741X
        using Python secrets module.
        """
        alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # excluded ambiguous characters (0, O, 1, I)
        while True:
            part1 = ''.join(secrets.choice(alphabet) for _ in range(4))
            part2 = ''.join(secrets.choice(alphabet) for _ in range(4))
            token = f"VB-{part1}-{part2}"
            if not Reservation.objects.filter(token=token).exists():
                return token

    @property
    def is_currently_expired(self):
        if self.status == 'ACTIVE' and timezone.now() > self.expires_at:
            return True
        return False


class BloodIssueRecord(models.Model):
    reservation = models.OneToOneField(Reservation, on_delete=models.PROTECT, related_name='issue_record')
    request_reference = models.CharField(max_length=25)
    token = models.CharField(max_length=25)
    blood_group = models.CharField(max_length=5)
    units_issued = models.PositiveIntegerField()
    patient_name = models.CharField(max_length=150)
    hospital_name = models.CharField(max_length=200)
    
    prescription_verified = models.BooleanField(default=True, help_text="Original doctor prescription inspected & verified")
    id_proof_verified = models.BooleanField(default=True, help_text="Government photo ID verified")
    compatibility_checked = models.BooleanField(default=True, help_text="Standard medical cross-matching / authorized compatibility checks completed")
    
    authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='authorized_blood_issues'
    )
    issued_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True, default='', help_text="Blood bag serial numbers or notes")

    class Meta:
        ordering = ['-issued_at']
        verbose_name = 'Blood Issue Record'
        verbose_name_plural = 'Blood Issue Records'

    def __str__(self):
        return f"Issued: {self.units_issued}U of {self.blood_group} for {self.patient_name} ({self.token})"


class StockAuditLog(models.Model):
    CHANGE_TYPE_CHOICES = [
        ('MANUAL_UPDATE', 'Manual Stock Adjustment'),
        ('BLOOD_ISSUE', 'Physical Blood Issue'),
        ('RESTOCK_DONATION', 'Blood Donation Drive / New Units'),
        ('RESERVATION_EXPIRED', 'Reservation Expiry Release'),
        ('RESERVATION_CANCELLED', 'Reservation Cancellation Release'),
        ('DISCARD', 'Damaged / Discarded Unit'),
        ('INITIAL_CONFIG', 'Initial Stock Setup'),
    ]

    blood_group = models.CharField(max_length=5)
    previous_physical_units = models.PositiveIntegerField()
    new_physical_units = models.PositiveIntegerField()
    change_type = models.CharField(max_length=30, choices=CHANGE_TYPE_CHOICES)
    change_reason = models.TextField()
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='stock_audit_entries'
    )
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Stock Audit Log'
        verbose_name_plural = 'Stock Audit Logs'

    def __str__(self):
        return f"{self.blood_group}: {self.previous_physical_units} -> {self.new_physical_units} ({self.change_type})"
