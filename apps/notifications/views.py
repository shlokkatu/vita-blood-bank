from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from .models import Notification

@login_required
def notification_list_view(request):
    notifications_qs = Notification.objects.filter(user=request.user).order_by('-created_at')
    paginator = Paginator(notifications_qs, 15)
    page_number = request.GET.get('page')
    notifications = paginator.get_page(page_number)

    return render(request, 'notifications/notification_list.html', {
        'notifications': notifications,
        'title': 'My Notifications'
    })

@login_required
def mark_notification_read_view(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read = True
    notif.save()
    messages.success(request, "Notification marked as read.")
    return redirect('notifications:list')

@login_required
def mark_all_read_view(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    messages.success(request, "All notifications marked as read.")
    return redirect('notifications:list')
