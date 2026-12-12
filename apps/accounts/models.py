from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import RegexValidator

phone_regex = RegexValidator(
    regex=r'^\+?[0-9]{10,15}$',
    message="Phone number must be entered in the format: '+999999999' or '9876543210'. 10 to 15 digits allowed."
)

class User(AbstractUser):
    ROLE_CHOICES = [
        ('USER', 'Public Requester / Citizen'),
        ('ADMIN', 'Blood Bank Administrator / Staff'),
    ]

    full_name = models.CharField(max_length=150, help_text="Full legal name of the user")
    email = models.EmailField(unique=True, help_text="Valid email address for communications")
    phone_number = models.CharField(validators=[phone_regex], max_length=16, help_text="Mobile number for SMS token delivery")
    address = models.TextField(blank=True, default='', help_text="Residential or contact address")
    city = models.CharField(max_length=100, blank=True, default='', help_text="City / Location")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='USER')

    class Meta:
        ordering = ['-date_joined']
        verbose_name = 'User Account'
        verbose_name_plural = 'User Accounts'

    def __str__(self):
        return f"{self.full_name or self.username} ({self.get_role_display()})"

    @property
    def is_blood_admin(self):
        return self.role == 'ADMIN' or self.is_superuser or self.is_staff
