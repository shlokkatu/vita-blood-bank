from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import timedelta

from apps.blood_bank.models import BloodInventory, BloodRequest, Reservation, StockAuditLog
from apps.blood_bank.services import InventoryReservationService

User = get_user_model()

class RequestsReservationsTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.password = 'TestPassword123'
        
        self.user1 = User.objects.create_user(
            username='user_alpha',
            email='user_alpha@example.com',
            password=self.password,
            full_name='Alpha Requester',
            phone_number='9800000001',
            city='Mumbai',
            role='USER'
        )

        self.user2 = User.objects.create_user(
            username='user_beta',
            email='user_beta@example.com',
            password=self.password,
            full_name='Beta Requester',
            phone_number='9800000002',
            city='Pune',
            role='USER'
        )

        self.admin = User.objects.create_user(
            username='admin_staff',
            email='admin.staff@example.com',
            password=self.password,
            role='ADMIN',
            is_staff=True
        )

        InventoryReservationService.ensure_blood_groups_exist()
        
        # Configure B+ stock: Physical = 10, Capacity = 20
        InventoryReservationService.update_inventory_stock(
            blood_group='B+',
            new_physical_units=10,
            configured_capacity=20,
            admin_user=self.admin,
            reason="Setup initial stock"
        )

    def test_request_submission(self):
        self.client.login(username='user_alpha', password=self.password)
        res = self.client.post(reverse('blood_bank:request_blood'), {
            'requester_name': 'Alpha Requester',
            'contact_number': '9800000001',
            'patient_name': 'Patient Alpha',
            'relationship_to_patient': 'SELF',
            'blood_group': 'B+',
            'units_requested': 2,
            'hospital_name': 'Lilavati Hospital',
            'city_location': 'Mumbai',
            'urgency': 'URGENT',
            'prescription_acknowledged': True
        })
        self.assertEqual(res.status_code, 302)
        req = BloodRequest.objects.get(user=self.user1)
        self.assertTrue(req.reference.startswith('VBR-'))
        self.assertEqual(req.status, 'PENDING')
        self.assertEqual(req.units_requested, 2)

    def test_user_data_isolation(self):
        # User 1 submits a request
        req1 = BloodRequest.objects.create(
            user=self.user1,
            requester_name=self.user1.full_name,
            contact_number=self.user1.phone_number,
            patient_name='Patient Alpha',
            blood_group='B+',
            units_requested=1,
            hospital_name='City Hospital',
            city_location='Mumbai',
            prescription_acknowledged=True
        )

        # User 2 logs in and tries to access User 1's request tracking page
        self.client.login(username='user_beta', password=self.password)
        res = self.client.get(reverse('blood_bank:track_request', kwargs={'reference': req1.reference}))
        # User 2 must get 404 (user isolation)
        self.assertEqual(res.status_code, 404)

        # User 1 logs in and can view their own request
        self.client.login(username='user_alpha', password=self.password)
        res1 = self.client.get(reverse('blood_bank:track_request', kwargs={'reference': req1.reference}))
        self.assertEqual(res1.status_code, 200)

    def test_approval_reserves_stock_without_decreasing_physical(self):
        inv = BloodInventory.objects.get(blood_group='B+')
        initial_physical = inv.physical_units  # 10
        self.assertEqual(inv.available_units, 10)

        req = BloodRequest.objects.create(
            user=self.user1,
            requester_name=self.user1.full_name,
            contact_number=self.user1.phone_number,
            patient_name='Patient Alpha',
            blood_group='B+',
            units_requested=2,
            hospital_name='City Hospital',
            city_location='Mumbai',
            prescription_acknowledged=True
        )

        # Admin approves the request
        reservation = InventoryReservationService.approve_and_reserve_request(req, self.admin)
        inv.refresh_from_db()

        # PHYSICAL UNITS MUST REMAIN UNCHANGED
        self.assertEqual(inv.physical_units, initial_physical)
        # Active reserved must equal 2
        self.assertEqual(inv.active_reserved_units, 2)
        # Available units must decrease from 10 to 8
        self.assertEqual(inv.available_units, 8)
        self.assertEqual(req.status, 'ACCEPTED_RESERVED')
        self.assertTrue(reservation.token.startswith('VB-'))

    def test_insufficient_stock_prevents_approval(self):
        # Request 15 units when physical available is 10
        req = BloodRequest.objects.create(
            user=self.user1,
            requester_name=self.user1.full_name,
            contact_number=self.user1.phone_number,
            patient_name='Patient Alpha',
            blood_group='B+',
            units_requested=10,
            hospital_name='City Hospital',
            city_location='Mumbai',
            prescription_acknowledged=True
        )
        # First 10 units reservation succeeds
        InventoryReservationService.approve_and_reserve_request(req, self.admin)

        # Second request for same group
        req2 = BloodRequest.objects.create(
            user=self.user2,
            requester_name=self.user2.full_name,
            contact_number=self.user2.phone_number,
            patient_name='Patient Beta',
            blood_group='B+',
            units_requested=1,
            hospital_name='City Hospital',
            city_location='Mumbai',
            prescription_acknowledged=True
        )

        # Must raise ValidationError for insufficient stock
        with self.assertRaises(ValidationError):
            InventoryReservationService.approve_and_reserve_request(req2, self.admin)

    def test_cancellation_releases_reserved_stock(self):
        req = BloodRequest.objects.create(
            user=self.user1,
            requester_name=self.user1.full_name,
            contact_number=self.user1.phone_number,
            patient_name='Patient Alpha',
            blood_group='B+',
            units_requested=3,
            hospital_name='City Hospital',
            city_location='Mumbai',
            prescription_acknowledged=True
        )
        res = InventoryReservationService.approve_and_reserve_request(req, self.admin)
        inv = BloodInventory.objects.get(blood_group='B+')
        self.assertEqual(inv.available_units, 7)

        # Cancel the reservation
        InventoryReservationService.cancel_reservation(res, self.user1, "Patient no longer in surgery")
        inv.refresh_from_db()
        self.assertEqual(res.status, 'CANCELLED')
        # Reserved units restored to available pool
        self.assertEqual(inv.active_reserved_units, 0)
        self.assertEqual(inv.available_units, 10)
        self.assertEqual(inv.physical_units, 10)

    def test_expired_reservations_release_stock(self):
        req = BloodRequest.objects.create(
            user=self.user1,
            requester_name=self.user1.full_name,
            contact_number=self.user1.phone_number,
            patient_name='Patient Alpha',
            blood_group='B+',
            units_requested=4,
            hospital_name='City Hospital',
            city_location='Mumbai',
            prescription_acknowledged=True
        )
        res = InventoryReservationService.approve_and_reserve_request(req, self.admin)
        inv = BloodInventory.objects.get(blood_group='B+')
        self.assertEqual(inv.available_units, 6)

        # Fast-forward expiry into the past
        res.expires_at = timezone.now() - timedelta(hours=1)
        res.save()

        # Run cleanup
        released_count = InventoryReservationService.cleanup_expired_reservations()
        self.assertEqual(released_count, 1)

        inv.refresh_from_db()
        res.refresh_from_db()
        self.assertEqual(res.status, 'EXPIRED')
        self.assertEqual(inv.active_reserved_units, 0)
        self.assertEqual(inv.available_units, 10)
