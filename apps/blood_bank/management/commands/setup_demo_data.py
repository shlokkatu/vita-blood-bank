from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta

from apps.blood_bank.models import BloodInventory, BloodRequest, Reservation, StockAuditLog
from apps.blood_bank.services import InventoryReservationService

User = get_user_model()

class Command(BaseCommand):
    help = "Initializes demonstration data for college presentation / local evaluation (NEVER RUN IN PRODUCTION)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING("Setting up Vita Blood Bank Demonstration Data..."))

        # 1. Create or retrieve demo staff admin
        admin_user, created_admin = User.objects.get_or_create(
            username='vita_admin',
            defaults={
                'email': 'admin@vitabloodbank.org',
                'full_name': 'Dr. Vikram Malhotra (Admin)',
                'phone_number': '9876543210',
                'city': 'Mumbai',
                'role': 'ADMIN',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        if created_admin:
            admin_user.set_password('VitaAdmin@123')
            admin_user.save()
            self.stdout.write(self.style.SUCCESS("Created demo administrator: vita_admin / VitaAdmin@123"))
        else:
            self.stdout.write("Demo administrator vita_admin already exists.")

        # 2. Create or retrieve demo public user
        citizen_user, created_user = User.objects.get_or_create(
            username='rahul_user',
            defaults={
                'email': 'rahul.sharma@example.com',
                'full_name': 'Rahul Sharma',
                'phone_number': '9820011223',
                'city': 'Mumbai',
                'address': 'Flat 402, Sunshine Apts, Bandra West',
                'role': 'USER',
                'is_staff': False,
            }
        )
        if created_user:
            citizen_user.set_password('VitaUser@123')
            citizen_user.save()
            self.stdout.write(self.style.SUCCESS("Created demo citizen user: rahul_user / VitaUser@123"))
        else:
            self.stdout.write("Demo citizen user rahul_user already exists.")

        # 3. Configure all 8 blood groups with realistic sample units
        stock_data = {
            'A+': {'units': 14, 'capacity': 25},
            'A-': {'units': 5, 'capacity': 15},
            'B+': {'units': 18, 'capacity': 30},
            'B-': {'units': 4, 'capacity': 15},
            'AB+': {'units': 8, 'capacity': 20},
            'AB-': {'units': 2, 'capacity': 10},
            'O+': {'units': 22, 'capacity': 35},
            'O-': {'units': 3, 'capacity': 15},
        }

        for group, conf in stock_data.items():
            inv, _ = BloodInventory.objects.get_or_create(blood_group=group)
            inv.physical_units = conf['units']
            inv.configured_capacity = conf['capacity']
            inv.is_configured = True
            inv.last_updated_by = admin_user
            inv.save()

            StockAuditLog.objects.get_or_create(
                blood_group=group,
                previous_physical_units=0,
                new_physical_units=conf['units'],
                change_type='INITIAL_CONFIG',
                defaults={
                    'change_reason': 'Demonstration stock initialized',
                    'changed_by': admin_user
                }
            )

        self.stdout.write(self.style.SUCCESS("Configured all 8 blood group inventories."))

        # 4. Create sample pending request
        pending_req, req_created = BloodRequest.objects.get_or_create(
            user=citizen_user,
            patient_name='Sunita Sharma',
            blood_group='O+',
            defaults={
                'requester_name': citizen_user.full_name,
                'contact_number': citizen_user.phone_number,
                'relationship_to_patient': 'PARENT',
                'units_requested': 2,
                'hospital_name': 'KEM Hospital, Ward 5B',
                'city_location': 'Mumbai',
                'urgency': 'URGENT',
                'message': 'Scheduled surgery transfusion support needed tomorrow morning.',
                'prescription_acknowledged': True,
                'status': 'PENDING'
            }
        )
        if req_created:
            self.stdout.write(self.style.SUCCESS(f"Created sample pending request: {pending_req.reference}"))

        # 5. Create sample approved request with active reservation token
        approved_req, app_created = BloodRequest.objects.get_or_create(
            user=citizen_user,
            patient_name='Rahul Sharma',
            blood_group='B+',
            defaults={
                'requester_name': citizen_user.full_name,
                'contact_number': citizen_user.phone_number,
                'relationship_to_patient': 'SELF',
                'units_requested': 1,
                'hospital_name': 'Lilavati Hospital, OPD 2',
                'city_location': 'Mumbai',
                'urgency': 'ROUTINE',
                'message': 'Anemia treatment unit prescribed by Dr. Mehta.',
                'prescription_acknowledged': True,
                'status': 'PENDING'
            }
        )
        if app_created:
            try:
                res = InventoryReservationService.approve_and_reserve_request(approved_req, admin_user)
                self.stdout.write(self.style.SUCCESS(f"Approved sample request {approved_req.reference} with Token: {res.token}"))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Error approving sample request: {e}"))

        self.stdout.write(self.style.SUCCESS("\nDemonstration data initialization complete!"))
        self.stdout.write("===============================================")
        self.stdout.write("Demo Administrator:  vita_admin  /  VitaAdmin@123")
        self.stdout.write("Demo Citizen User:    rahul_user  /  VitaUser@123")
        self.stdout.write("===============================================\n")
