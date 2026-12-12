from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q

from .models import CustomerSupportTicket
from .forms import CreateTicketForm, AdminTicketResponseForm
from apps.notifications.models import Notification

@login_required
def ticket_list_view(request):
    """User view to see only their own tickets"""
    tickets_qs = CustomerSupportTicket.objects.filter(user=request.user).order_by('-created_at')
    paginator = Paginator(tickets_qs, 10)
    page_number = request.GET.get('page')
    tickets = paginator.get_page(page_number)

    return render(request, 'support/ticket_list.html', {
        'tickets': tickets,
        'title': 'Customer Care Support'
    })


@login_required
def create_ticket_view(request):
    if request.method == 'POST':
        form = CreateTicketForm(request.POST)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.user = request.user
            ticket.save()

            messages.success(request, f"Support ticket #{ticket.ticket_id} submitted successfully. Our care team will respond promptly.")
            return redirect('support:ticket_detail', ticket_id=ticket.ticket_id)
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        req_ref = request.GET.get('req_ref', '')
        initial = {'related_request_ref': req_ref} if req_ref else {}
        form = CreateTicketForm(initial=initial)

    return render(request, 'support/create_ticket.html', {
        'form': form,
        'title': 'Submit Support Ticket'
    })


@login_required
def ticket_detail_view(request, ticket_id):
    """
    Detailed view of a ticket.
    Regular user can only view their own ticket.
    Admin can view and submit responses.
    """
    if request.user.is_blood_admin:
        ticket = get_object_or_404(CustomerSupportTicket, ticket_id=ticket_id)
    else:
        ticket = get_object_or_404(CustomerSupportTicket, ticket_id=ticket_id, user=request.user)

    admin_form = None
    if request.user.is_blood_admin:
        if request.method == 'POST':
            admin_form = AdminTicketResponseForm(request.POST, instance=ticket)
            if admin_form.is_valid():
                ticket = admin_form.save(commit=False)
                ticket.responded_by = request.user
                ticket.responded_at = timezone.now()
                ticket.save()

                # Notify the ticket owner
                Notification.objects.create(
                    user=ticket.user,
                    title=f"Support Ticket #{ticket.ticket_id} Updated",
                    message=f"The support team responded to your query '{ticket.subject}'. Status: {ticket.get_status_display()}.",
                    notification_type='GENERAL'
                )

                messages.success(request, "Ticket response saved and user notified.")
                return redirect('support:ticket_detail', ticket_id=ticket.ticket_id)
        else:
            admin_form = AdminTicketResponseForm(instance=ticket)

    return render(request, 'support/ticket_detail.html', {
        'ticket': ticket,
        'admin_form': admin_form,
        'title': f"Ticket #{ticket.ticket_id}"
    })


@login_required
def admin_tickets_list_view(request):
    """Admin view to manage all support queries"""
    if not request.user.is_blood_admin:
        messages.error(request, "Access restricted to administrators.")
        return redirect('accounts:dashboard')

    status_filter = request.GET.get('status', '').strip()
    category_filter = request.GET.get('category', '').strip()
    search_query = request.GET.get('q', '').strip()

    tickets_qs = CustomerSupportTicket.objects.all().order_by('-created_at')

    if status_filter:
        tickets_qs = tickets_qs.filter(status=status_filter)
    if category_filter:
        tickets_qs = tickets_qs.filter(category=category_filter)
    if search_query:
        tickets_qs = tickets_qs.filter(
            Q(ticket_id__icontains=search_query) |
            Q(subject__icontains=search_query) |
            Q(message__icontains=search_query) |
            Q(user__username__icontains=search_query) |
            Q(user__full_name__icontains=search_query)
        )

    paginator = Paginator(tickets_qs, 15)
    page_number = request.GET.get('page')
    tickets = paginator.get_page(page_number)

    return render(request, 'dashboard/admin_support.html', {
        'tickets': tickets,
        'status_filter': status_filter,
        'category_filter': category_filter,
        'search_query': search_query,
        'categories': CustomerSupportTicket.CATEGORY_CHOICES,
        'statuses': CustomerSupportTicket.STATUS_CHOICES,
        'title': 'Customer Care Messages'
    })
