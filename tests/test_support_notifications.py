from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

from apps.support.models import CustomerSupportTicket
from apps.notifications.models import Notification
from apps.notifications.sms_service import send_reservation_token_sms

User = get_user_model()

class SupportAndNotificationsTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.password = 'TestPassword123'
        
        self.user1 = User.objects.create_user(
            username='support_user1',
            email='support1@example.com',
            password=self.password,
            role='USER'
        )

        self.user2 = User.objects.create_user(
            username='support_user2',
            email='support2@example.com',
            password=self.password,
            role='USER'
        )

        self.admin = User.objects.create_user(
            username='support_admin',
            email='support.admin@example.com',
            password=self.password,
            role='ADMIN',
            is_staff=True
        )

    def test_support_ticket_creation(self):
        self.client.login(username='support_user1', password=self.password)
        res = self.client.post(reverse('support:create'), {
            'subject': 'Question regarding token expiry',
            'category': 'TOKEN_RELATED',
            'related_request_ref': 'VBR-123456',
            'message': 'Can the 48-hour deadline be extended for patient travel?'
        })
        self.assertEqual(res.status_code, 302)
        ticket = CustomerSupportTicket.objects.get(user=self.user1)
        self.assertTrue(ticket.ticket_id.startswith('TIC-'))
        self.assertEqual(ticket.status, 'OPEN')

    def test_user_cannot_view_others_ticket(self):
        ticket = CustomerSupportTicket.objects.create(
            user=self.user1,
            subject='Confidential enquiry',
            category='GENERAL_ENQUIRY',
            message='Private account question'
        )

        self.client.login(username='support_user2', password=self.password)
        res = self.client.get(reverse('support:ticket_detail', kwargs={'ticket_id': ticket.ticket_id}))
        self.assertEqual(res.status_code, 404)

        # Admin can view all tickets
        self.client.login(username='support_admin', password=self.password)
        res_admin = self.client.get(reverse('support:ticket_detail', kwargs={'ticket_id': ticket.ticket_id}))
        self.assertEqual(res_admin.status_code, 200)

    def test_in_app_notifications(self):
        notif = Notification.objects.create(
            user=self.user1,
            title="Blood Request Accepted",
            message="Your token is VB-ABCD-1234",
            notification_type='TOKEN_ISSUED'
        )
        self.assertFalse(notif.is_read)

        self.client.login(username='support_user1', password=self.password)
        res = self.client.get(reverse('notifications:mark_read', kwargs={'pk': notif.pk}))
        self.assertEqual(res.status_code, 302)
        notif.refresh_from_db()
        self.assertTrue(notif.is_read)

    def test_sms_service_unconfigured_mode(self):
        # In local test/dev environment, SMS gateway is disabled or missing credentials
        result = send_reservation_token_sms(
            phone_number='9876543210',
            token='VB-TEST-9999',
            patient_name='Test Patient',
            blood_group='O+',
            units=1,
            expiry_date='Tomorrow 10:00 AM'
        )
        # MUST NOT claim fake success
        self.assertFalse(result['success'])
        self.assertTrue(result['simulated'])
        self.assertIn("simulation mode", result['message'])
