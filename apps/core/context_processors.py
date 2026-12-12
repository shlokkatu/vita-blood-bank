from apps.notifications.models import Notification

def app_context(request):
    unread_count = 0
    if request.user.is_authenticated:
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()

    return {
        'BRAND_NAME': 'Vita Blood Bank',
        'TAGLINE': 'Every Drop Counts, Every Life Matters.',
        'PROTOTYPE_DISCLAIMER': (
            'Educational Prototype Notice: Vita Blood Bank is a digital management system. '
            'Online reservations are reservation references only and do not constitute clinical authorization '
            'or medical clearance. Blood collection requires original doctor prescription and authorized hospital verification.'
        ),
        'unread_notifications_count': unread_count,
    }
