from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from apps.blood_bank.models import BloodInventory, StockAuditLog, BLOOD_GROUP_KEYS
from apps.blood_bank.services import InventoryReservationService

User = get_user_model()

class InventoryStockTestCase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_stock',
            email='admin.stock@example.com',
            password='TestPassword123',
            role='ADMIN',
            is_staff=True
        )
        InventoryReservationService.ensure_blood_groups_exist()

    def test_all_eight_blood_groups_exist(self):
        count = BloodInventory.objects.count()
        self.assertEqual(count, 8)
        groups = list(BloodInventory.objects.values_list('blood_group', flat=True))
        for bg in BLOOD_GROUP_KEYS:
            self.assertIn(bg, groups)

    def test_unconfigured_stock_displays_not_updated(self):
        inv = BloodInventory.objects.get(blood_group='O+')
        self.assertFalse(inv.is_configured)
        self.assertEqual(inv.status_label, "Not Updated")
        self.assertEqual(inv.stock_percentage, 0.0)

    def test_stock_update_and_percentage_calculation(self):
        # Physical = 10, Reserved = 0, Capacity = 20 -> 50%
        inv = InventoryReservationService.update_inventory_stock(
            blood_group='O+',
            new_physical_units=10,
            configured_capacity=20,
            admin_user=self.admin,
            reason="Routine donation drive"
        )
        self.assertTrue(inv.is_configured)
        self.assertEqual(inv.physical_units, 10)
        self.assertEqual(inv.available_units, 10)
        self.assertEqual(inv.stock_percentage, 50.0)
        self.assertEqual(inv.status_label, "Sufficient")

        # Verify audit log was created
        audit = StockAuditLog.objects.filter(blood_group='O+').first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.new_physical_units, 10)
        self.assertEqual(audit.changed_by, self.admin)

    def test_zero_capacity_validation(self):
        with self.assertRaises(ValidationError):
            InventoryReservationService.update_inventory_stock(
                blood_group='A+',
                new_physical_units=5,
                configured_capacity=0,
                admin_user=self.admin,
                reason="Invalid capacity test"
            )

    def test_percentage_capped_at_hundred(self):
        # Physical = 25, Capacity = 20 -> 100% max
        inv = InventoryReservationService.update_inventory_stock(
            blood_group='B+',
            new_physical_units=25,
            configured_capacity=20,
            admin_user=self.admin,
            reason="Surplus donation"
        )
        self.assertEqual(inv.stock_percentage, 100.0)
