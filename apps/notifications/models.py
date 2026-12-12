from django.db import models
from django.conf import settings

class Notification(models.Model):
    NOTIFICATION_TYPES = [
        ('REQUEST_UPDATE', 'Blood Request Update'),
        ('TOKEN_ISSUED', 'Reservation Token Issued'),
        ('ALERT', 'Important Alert'),
        ('GENERAL', 'General Announcement'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=30, choices=NOTIFICATION_TYPES, default='GENERAL')
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'In-App Notification'
        verbose_name_plural = 'In-App Notifications'

    def __str__(self):
        return f"Notification for {self.user.username}: {self.title}"
