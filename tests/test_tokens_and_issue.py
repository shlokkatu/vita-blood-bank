from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.blood_bank.models import BloodInventory, BloodRequest, Reservation, BloodIssueRecord, StockAuditLog
from apps.blood_bank.services import InventoryReservationService

User = get_user_model()

class TokensAndIssueTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='token_user',
            email='token.user@example.com',
            password='TestPassword123',
            role='USER'
        )

        self.admin = User.objects.create_user(
            username='admin_issue',
            email='admin.issue@example.com',
            password='TestPassword123',
            role='ADMIN',
            is_staff=True
        )

        InventoryReservationService.ensure_blood_groups_exist()
        InventoryReservationService.update_inventory_stock(
            blood_group='A+',
            new_physical_units=10,
            configured_capacity=20,
            admin_user=self.admin,
            reason="Initial stock"
        )

        self.request = BloodRequest.objects.create(
            user=self.user,
            requester_name='Token User',
            contact_number='9800000003',
            patient_name='Patient A-Plus',
            blood_group='A+',
            units_requested=2,
            hospital_name='Apollo Hospital',
            city_location='Mumbai',
            prescription_acknowledged=True
        )

        self.reservation = InventoryReservationService.approve_and_reserve_request(self.request, self.admin)

    def test_unique_token_format(self):
        token = self.reservation.token
        self.assertTrue(token.startswith('VB-'))
        parts = token.split('-')
        self.assertEqual(len(parts), 3)
        self.assertEqual(len(parts[1]), 4)
        self.assertEqual(len(parts[2]), 4)

    def test_token_check_in(self):
        res, outcome, msg = InventoryReservationService.check_in_token(self.reservation.token, self.admin)
        self.assertEqual(outcome, 'VALID_CHECKED_IN')
        self.assertEqual(res.status, 'CHECKED_IN')
        self.assertIsNotNone(res.verified_at)
        self.assertEqual(res.verified_by, self.admin)

    def test_invalid_token_handling(self):
        res, outcome, msg = InventoryReservationService.check_in_token('VB-FAKE-9999', self.admin)
        self.assertEqual(outcome, 'INVALID_TOKEN')
        self.assertIsNone(res)

    def test_blood_issue_decrements_physical_stock_exactly_once(self):
        inv = BloodInventory.objects.get(blood_group='A+')
        initial_physical = inv.physical_units  # 10
        self.assertEqual(inv.available_units, 8)  # 10 - 2

        # Clinical issue
        issue_rec = InventoryReservationService.issue_blood(
            reservation=self.reservation,
            admin_user=self.admin,
            prescription_verified=True,
            id_proof_verified=True,
            compatibility_checked=True,
            notes="Blood bag batch BB-10928, cross-match verified"
        )

        inv.refresh_from_db()
        self.reservation.refresh_from_db()
        self.request.refresh_from_db()

        # PHYSICAL STOCK MUST DECREASE BY 2 UNITS (from 10 to 8)
        self.assertEqual(inv.physical_units, 8)
        # Active reserved must reset to 0
        self.assertEqual(inv.active_reserved_units, 0)
        # Available units = Physical (8) - Reserved (0) = 8
        self.assertEqual(inv.available_units, 8)

        # Status updates
        self.assertEqual(self.reservation.status, 'CONSUMED_ISSUED')
        self.assertEqual(self.request.status, 'ISSUED')
        self.assertEqual(issue_rec.units_issued, 2)
        self.assertEqual(issue_rec.blood_group, 'A+')

        # Audit log verification
        audit = StockAuditLog.objects.filter(change_type='BLOOD_ISSUE').first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.previous_physical_units, 10)
        self.assertEqual(audit.new_physical_units, 8)

    def test_duplicate_issue_prevention(self):
        # First issue succeeds
        InventoryReservationService.issue_blood(
            reservation=self.reservation,
            admin_user=self.admin,
            prescription_verified=True,
            id_proof_verified=True,
            compatibility_checked=True
        )

        # Attempt second issue with same reservation must raise ValidationError
        with self.assertRaises(ValidationError):
            InventoryReservationService.issue_blood(
                reservation=self.reservation,
                admin_user=self.admin,
                prescription_verified=True,
                id_proof_verified=True,
                compatibility_checked=True
            )

    def test_issue_requires_clinical_checks(self):
        # Missing prescription verification
        with self.assertRaises(ValidationError):
            InventoryReservationService.issue_blood(
                reservation=self.reservation,
                admin_user=self.admin,
                prescription_verified=False,
                id_proof_verified=True,
                compatibility_checked=True
            )

        # Missing cross-match
        with self.assertRaises(ValidationError):
            InventoryReservationService.issue_blood(
                reservation=self.reservation,
                admin_user=self.admin,
                prescription_verified=True,
                id_proof_verified=True,
                compatibility_checked=False
            )
