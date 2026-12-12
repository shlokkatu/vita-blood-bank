from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()

class AccountsTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.user_password = 'TestPassword123'
        self.user = User.objects.create_user(
            username='citizen_user',
            email='citizen@example.com',
            password=self.user_password,
            full_name='Citizen Tester',
            phone_number='9876543210',
            city='Mumbai',
            role='USER'
        )

        self.admin = User.objects.create_user(
            username='admin_user',
            email='admin@vitabloodbank.org',
            password=self.user_password,
            full_name='Staff Admin',
            phone_number='9876543211',
            city='Mumbai',
            role='ADMIN',
            is_staff=True,
            is_superuser=True
        )

    def test_user_registration(self):
        response = self.client.post(reverse('accounts:register'), {
            'full_name': 'New Requester',
            'username': 'newrequester',
            'email': 'new@example.com',
            'phone_number': '9822334455',
            'city': 'Pune',
            'address': 'MG Road 45',
            'password': 'SecurePassword@123',
            'confirm_password': 'SecurePassword@123'
        })
        self.assertEqual(response.status_code, 302)
        new_user = User.objects.get(username='newrequester')
        self.assertEqual(new_user.role, 'USER')
        self.assertFalse(new_user.is_staff)
        self.assertTrue(new_user.check_password('SecurePassword@123'))

    def test_duplicate_email_registration_rejected(self):
        response = self.client.post(reverse('accounts:register'), {
            'full_name': 'Another User',
            'username': 'unique_user',
            'email': 'citizen@example.com',  # Existing email
            'phone_number': '9822334455',
            'city': 'Pune',
            'password': 'SecurePassword@123',
            'confirm_password': 'SecurePassword@123'
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='unique_user').exists())

    def test_user_login_and_logout(self):
        login_res = self.client.post(reverse('accounts:login'), {
            'username_or_email': 'citizen_user',
            'password': self.user_password
        })
        self.assertEqual(login_res.status_code, 302)
        self.assertRedirects(login_res, reverse('accounts:dashboard'))

        logout_res = self.client.get(reverse('accounts:logout'))
        self.assertEqual(logout_res.status_code, 302)
        self.assertRedirects(logout_res, reverse('core:home'))

    def test_admin_login_redirects_to_admin_dashboard(self):
        login_res = self.client.post(reverse('accounts:login'), {
            'username_or_email': 'admin_user',
            'password': self.user_password
        })
        self.assertEqual(login_res.status_code, 302)
        self.assertRedirects(login_res, reverse('blood_bank:admin_dashboard'))

    def test_profile_update(self):
        self.client.login(username='citizen_user', password=self.user_password)
        res = self.client.post(reverse('accounts:profile'), {
            'full_name': 'Citizen Updated Name',
            'email': 'citizen@example.com',
            'phone_number': '9899001122',
            'city': 'Navi Mumbai',
            'address': 'Sector 17'
        })
        self.assertEqual(res.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, 'Citizen Updated Name')
        self.assertEqual(self.user.city, 'Navi Mumbai')

    def test_non_admin_cannot_access_admin_dashboard(self):
        self.client.login(username='citizen_user', password=self.user_password)
        res = self.client.get(reverse('blood_bank:admin_dashboard'))
        self.assertEqual(res.status_code, 302)
        self.assertRedirects(res, reverse('accounts:dashboard'))
