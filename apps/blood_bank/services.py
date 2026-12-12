from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.conf import settings

from .models import (
    BloodInventory, BloodRequest, Reservation, BloodIssueRecord,
    StockAuditLog, BLOOD_GROUP_KEYS
)
from apps.notifications.models import Notification
from apps.notifications.sms_service import send_reservation_token_sms

class InventoryReservationService:
    """
    Central service handling inventory management, reservation lifecycle,
    concurrency locking, audit logging, and blood issue execution.
    """

    @classmethod
    def ensure_blood_groups_exist(cls):
        """
        Ensures all 8 blood groups exist in the database.
        Default state is is_configured=False ('Not Updated').
        """
        created_count = 0
        for group in BLOOD_GROUP_KEYS:
            _, created = BloodInventory.objects.get_or_create(
                blood_group=group,
                defaults={
                    'physical_units': 0,
                    'configured_capacity': 20,
                    'is_configured': False
                }
            )
            if created:
                created_count += 1
        return created_count

    @classmethod
    @transaction.atomic
    def update_inventory_stock(cls, blood_group, new_physical_units, configured_capacity, admin_user, reason, change_type='MANUAL_UPDATE'):
        """
        Admin updates physical inventory.
        Validates that new physical units cannot be less than currently active reserved units.
        Logs to StockAuditLog.
        """
        inventory = BloodInventory.objects.select_for_update().get(blood_group=blood_group)

        # Release any expired reservations first to ensure accurate active count
        cls.cleanup_expired_reservations()

        active_reserved = inventory.active_reserved_units
        if new_physical_units < active_reserved:
            raise ValidationError(
                f"Cannot set physical units to {new_physical_units}. There are currently {active_reserved} units actively reserved by approved requests."
            )

        if configured_capacity <= 0:
            raise ValidationError("Configured capacity must be greater than zero.")

        previous_units = inventory.physical_units
        inventory.physical_units = new_physical_units
        inventory.configured_capacity = configured_capacity
        inventory.is_configured = True
        inventory.last_updated_by = admin_user
        inventory.save()

        # Record audit log
        StockAuditLog.objects.create(
            blood_group=blood_group,
            previous_physical_units=previous_units,
            new_physical_units=new_physical_units,
            change_type=change_type,
            change_reason=reason or f"Stock updated by {admin_user.username}",
            changed_by=admin_user
        )

        return inventory

    @classmethod
    @transaction.atomic
    def approve_and_reserve_request(cls, blood_request, admin_user, expiry_hours=None):
        """
        Admin accepts a request and creates a reservation.
        Locks inventory row using select_for_update() to prevent race conditions.
        Does NOT decrease physical units on reservation.
        """
        if blood_request.status in ['ACCEPTED_RESERVED', 'CHECKED_IN', 'ISSUED']:
            raise ValidationError("This request is already approved or completed.")

        if hasattr(blood_request, 'reservation') and blood_request.reservation.status in ['ACTIVE', 'CHECKED_IN']:
            raise ValidationError("An active reservation already exists for this request.")

        # Release any expired reservations first
        cls.cleanup_expired_reservations()

        # Row-level lock on inventory
        inventory = BloodInventory.objects.select_for_update().get(blood_group=blood_request.blood_group)

        if not inventory.is_configured:
            raise ValidationError(f"Blood stock for {blood_request.blood_group} has not been configured by the administrator yet.")

        # Available = Physical - Active Reserved
        if inventory.available_units < blood_request.units_requested:
            raise ValidationError(
                f"Insufficient available stock for {blood_request.blood_group}. "
                f"Available: {inventory.available_units} units, Requested: {blood_request.units_requested} units."
            )

        # Generate secure random token
        token = Reservation.generate_unique_token()

        if expiry_hours is None:
            expiry_hours = getattr(settings, 'DEFAULT_RESERVATION_EXPIRY_HOURS', 48)

        expires_at = timezone.now() + timedelta(hours=expiry_hours)

        # Create or update reservation
        if hasattr(blood_request, 'reservation'):
            reservation = blood_request.reservation
            reservation.token = token
            reservation.inventory = inventory
            reservation.units_reserved = blood_request.units_requested
            reservation.status = 'ACTIVE'
            reservation.expires_at = expires_at
            reservation.verified_at = None
            reservation.verified_by = None
            reservation.issued_at = None
            reservation.issued_by = None
            reservation.save()
        else:
            reservation = Reservation.objects.create(
                request=blood_request,
                inventory=inventory,
                token=token,
                units_reserved=blood_request.units_requested,
                status='ACTIVE',
                expires_at=expires_at
            )

        blood_request.status = 'ACCEPTED_RESERVED'
        blood_request.admin_notes = f"Approved and stock reserved by {admin_user.username} on {timezone.now().strftime('%d-%b-%Y %I:%M %p')}"
        blood_request.save()

        # In-app notification to requester
        Notification.objects.create(
            user=blood_request.user,
            title="Blood Request Accepted & Reserved",
            message=(
                f"Great news! Your request ({blood_request.reference}) for {blood_request.units_requested} unit(s) of "
                f"{blood_request.blood_group} has been accepted. Your collection token is: {token}. "
                f"Please visit before {expires_at.strftime('%d-%b-%Y %I:%M %p')} with your original doctor's prescription."
            ),
            notification_type='TOKEN_ISSUED'
        )

        # Dispatch SMS via service (falls back gracefully with clear development status)
        send_reservation_token_sms(
            phone_number=blood_request.contact_number,
            token=token,
            patient_name=blood_request.patient_name,
            blood_group=blood_request.blood_group,
            units=blood_request.units_requested,
            expiry_date=expires_at.strftime('%d-%b-%Y %I:%M %p')
        )

        return reservation

    @classmethod
    @transaction.atomic
    def reject_request(cls, blood_request, admin_user, rejection_reason):
        """
        Admin rejects a request with an explanation.
        """
        blood_request.status = 'REJECTED'
        blood_request.rejection_reason = rejection_reason or "Stock unavailable or clinical guidelines not met."
        blood_request.admin_notes = f"Rejected by {admin_user.username} on {timezone.now().strftime('%d-%b-%Y %I:%M %p')}: {blood_request.rejection_reason}"
        blood_request.save()

        # If it previously had an active reservation, release it
        if hasattr(blood_request, 'reservation') and blood_request.reservation.status in ['ACTIVE', 'CHECKED_IN']:
            res = blood_request.reservation
            res.status = 'CANCELLED'
            res.save()

        Notification.objects.create(
            user=blood_request.user,
            title="Blood Request Update: Not Approved",
            message=(
                f"Your request ({blood_request.reference}) for {blood_request.blood_group} could not be approved at this time. "
                f"Reason: {blood_request.rejection_reason}. Please contact customer care for assistance."
            ),
            notification_type='REQUEST_UPDATE'
        )
        return blood_request

    @classmethod
    @transaction.atomic
    def cancel_reservation(cls, reservation, cancelled_by, reason="Cancelled"):
        """
        Cancels reservation, immediately releasing reserved units back to available stock.
        Physical units were never decremented so they remain intact.
        """
        if reservation.status == 'CONSUMED_ISSUED':
            raise ValidationError("Cannot cancel a reservation that has already been issued.")

        reservation.status = 'CANCELLED'
        reservation.save()

        req = reservation.request
        req.status = 'CANCELLED'
        req.admin_notes = f"Reservation cancelled by {cancelled_by.username}: {reason}"
        req.save()

        Notification.objects.create(
            user=req.user,
            title="Reservation Cancelled",
            message=f"Your blood reservation ({reservation.token}) for request {req.reference} has been cancelled. Reason: {reason}",
            notification_type='REQUEST_UPDATE'
        )

        # Log audit
        StockAuditLog.objects.create(
            blood_group=req.blood_group,
            previous_physical_units=reservation.inventory.physical_units,
            new_physical_units=reservation.inventory.physical_units,
            change_type='RESERVATION_CANCELLED',
            change_reason=f"Reservation {reservation.token} cancelled. {reservation.units_reserved} units released to available pool.",
            changed_by=cancelled_by
        )
        return reservation

    @classmethod
    @transaction.atomic
    def check_in_token(cls, token_string, admin_user):
        """
        Marks a reservation as CHECKED_IN when the user arrives at the blood bank.
        """
        cls.cleanup_expired_reservations()

        try:
            reservation = Reservation.objects.select_for_update().get(token__iexact=token_string.strip())
        except Reservation.DoesNotExist:
            return None, "INVALID_TOKEN", "The entered token does not exist in our database."

        if reservation.status == 'EXPIRED' or reservation.is_currently_expired:
            reservation.status = 'EXPIRED'
            reservation.save()
            reservation.request.status = 'EXPIRED'
            reservation.request.save()
            return reservation, "EXPIRED", f"This token expired on {reservation.expires_at.strftime('%d-%b-%Y %I:%M %p')}. Reserved units have been released."

        if reservation.status == 'CANCELLED':
            return reservation, "CANCELLED", "This reservation has been cancelled."

        if reservation.status == 'CONSUMED_ISSUED':
            return reservation, "ALREADY_ISSUED", f"Blood units for this token were already issued on {reservation.issued_at.strftime('%d-%b-%Y %I:%M %p')}."

        # Mark as checked-in
        reservation.status = 'CHECKED_IN'
        reservation.verified_at = timezone.now()
        reservation.verified_by = admin_user
        reservation.save()

        reservation.request.status = 'CHECKED_IN'
        reservation.request.save()

        Notification.objects.create(
            user=reservation.request.user,
            title="Token Checked-In at Blood Bank",
            message=f"Your token {reservation.token} was verified at the counter by staff. Medical and prescription verification in progress.",
            notification_type='REQUEST_UPDATE'
        )

        return reservation, "VALID_CHECKED_IN", "Token successfully verified and marked Checked-In. Proceed with clinical prescription and cross-match verification."

    @classmethod
    @transaction.atomic
    def issue_blood(cls, reservation, admin_user, prescription_verified, id_proof_verified, compatibility_checked, notes=""):
        """
        FINAL STAGE: Actual blood issue.
        Physical units on hand are DECREASED EXACTLY ONCE.
        Reserved units are released.
        Cumulative issue logged.
        """
        if not prescription_verified:
            raise ValidationError("Original doctor's prescription must be physically verified before blood issue.")
        if not id_proof_verified:
            raise ValidationError("Valid identity proof must be verified before blood issue.")
        if not compatibility_checked:
            raise ValidationError("Authorized blood compatibility / cross-matching checks must be completed.")

        if reservation.status == 'CONSUMED_ISSUED':
            raise ValidationError("This reservation has already been issued! Duplicate issuance is strictly prevented.")

        if reservation.is_currently_expired:
            raise ValidationError("This reservation has expired.")

        # Lock inventory row
        inventory = BloodInventory.objects.select_for_update().get(pk=reservation.inventory_id)

        units = reservation.units_reserved
        if inventory.physical_units < units:
            raise ValidationError(
                f"Critical inventory error: Physical stock on hand ({inventory.physical_units}) is less than required units ({units})."
            )

        previous_physical = inventory.physical_units
        new_physical = previous_physical - units

        inventory.physical_units = new_physical
        inventory.last_updated_by = admin_user
        inventory.save()

        # Update Reservation status to CONSUMED_ISSUED
        now = timezone.now()
        reservation.status = 'CONSUMED_ISSUED'
        reservation.issued_at = now
        reservation.issued_by = admin_user
        reservation.save()

        # Update BloodRequest to ISSUED
        req = reservation.request
        req.status = 'ISSUED'
        req.admin_notes = f"Blood issued by {admin_user.username} on {now.strftime('%d-%b-%Y %I:%M %p')}. {notes}"
        req.save()

        # Create BloodIssueRecord
        issue_record = BloodIssueRecord.objects.create(
            reservation=reservation,
            request_reference=req.reference,
            token=reservation.token,
            blood_group=req.blood_group,
            units_issued=units,
            patient_name=req.patient_name,
            hospital_name=req.hospital_name,
            prescription_verified=prescription_verified,
            id_proof_verified=id_proof_verified,
            compatibility_checked=compatibility_checked,
            authorized_by=admin_user,
            notes=notes
        )

        # Audit log for physical stock deduction
        StockAuditLog.objects.create(
            blood_group=req.blood_group,
            previous_physical_units=previous_physical,
            new_physical_units=new_physical,
            change_type='BLOOD_ISSUE',
            change_reason=(
                f"Blood issued for Patient: {req.patient_name}, Token: {reservation.token}, "
                f"Units: {units}. Issue Record ID #{issue_record.id}"
            ),
            changed_by=admin_user
        )

        # Notify user
        Notification.objects.create(
            user=req.user,
            title="Blood Units Successfully Issued",
            message=(
                f"Blood units ({units}U of {req.blood_group}) for patient {req.patient_name} have been handed over. "
                f"Token {reservation.token} is now consumed. Thank you for choosing Vita Blood Bank."
            ),
            notification_type='REQUEST_UPDATE'
        )

        return issue_record

    @classmethod
    def cleanup_expired_reservations(cls):
        """
        Finds all active reservations past their expiry time, marks them EXPIRED,
        releasing their reserved units back to available pool.
        """
        now = timezone.now()
        expired_reservations = Reservation.objects.filter(
            status__in=['ACTIVE', 'CHECKED_IN'],
            expires_at__lt=now
        )
        count = 0
        for res in expired_reservations:
            with transaction.atomic():
                res.status = 'EXPIRED'
                res.save()
                req = res.request
                if req.status in ['ACCEPTED_RESERVED', 'CHECKED_IN']:
                    req.status = 'EXPIRED'
                    req.admin_notes = f"Reservation expired on {res.expires_at.strftime('%d-%b-%Y %I:%M %p')}."
                    req.save()

                # Audit log
                StockAuditLog.objects.create(
                    blood_group=req.blood_group,
                    previous_physical_units=res.inventory.physical_units,
                    new_physical_units=res.inventory.physical_units,
                    change_type='RESERVATION_EXPIRED',
                    change_reason=f"Reservation {res.token} expired. {res.units_reserved} units released to available pool.",
                    changed_by=None
                )
                count += 1
        return count
