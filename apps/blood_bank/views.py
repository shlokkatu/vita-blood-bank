from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Sum, Q
from django.utils import timezone
from datetime import timedelta

from .models import (
    BloodInventory, BloodRequest, Reservation, BloodIssueRecord,
    StockAuditLog, BLOOD_GROUP_KEYS, BLOOD_GROUP_CHOICES
)
from .forms import (
    BloodRequestForm, AdminStockUpdateForm, TokenVerificationForm,
    BloodIssueConfirmationForm
)
from .services import InventoryReservationService
from apps.accounts.models import User
from apps.notifications.models import Notification

# ==========================================
# USER FACING VIEWS
# ==========================================

def availability_view(request):
    """
    Shows recorded blood stock for all 8 groups.
    Calculates Available = Physical - Reserved.
    Accessible to both logged-in and public users.
    """
    InventoryReservationService.ensure_blood_groups_exist()
    InventoryReservationService.cleanup_expired_reservations()
    
    inventories = BloodInventory.objects.all().order_by('blood_group')
    
    total_physical = sum(i.physical_units for i in inventories)
    total_reserved = sum(i.active_reserved_units for i in inventories)
    total_available = sum(i.available_units for i in inventories)

    context = {
        'title': 'Blood Availability Dashboard',
        'inventories': inventories,
        'total_physical': total_physical,
        'total_reserved': total_reserved,
        'total_available': total_available,
    }
    return render(request, 'blood_bank/availability.html', context)


@login_required
def request_blood_view(request):
    """
    Allows authenticated users to submit a blood request.
    Prefills requester contact information from their account.
    """
    InventoryReservationService.ensure_blood_groups_exist()

    if request.method == 'POST':
        form = BloodRequestForm(request.POST)
        if form.is_valid():
            req = form.save(commit=False)
            req.user = request.user
            req.status = 'PENDING'
            req.save()

            Notification.objects.create(
                user=request.user,
                title="Blood Request Submitted",
                message=(
                    f"Your request ({req.reference}) for {req.units_requested} unit(s) of {req.blood_group} "
                    f"has been submitted and is currently pending administrator review."
                ),
                notification_type='REQUEST_UPDATE'
            )

            messages.success(
                request,
                f"Your blood request has been successfully registered with Reference #{req.reference}. "
                f"Our clinical staff will review recorded availability and notify you."
            )
            return redirect('blood_bank:track_request', reference=req.reference)
        else:
            messages.error(request, "Please review the form and correct the errors below.")
    else:
        initial = {
            'requester_name': request.user.full_name or request.user.username,
            'contact_number': request.user.phone_number,
            'city_location': request.user.city,
            'patient_name': request.user.full_name or '',
            'relationship_to_patient': 'SELF',
        }
        form = BloodRequestForm(initial=initial)

    inventories = BloodInventory.objects.all().order_by('blood_group')
    return render(request, 'blood_bank/request_blood.html', {
        'form': form,
        'title': 'Request Blood Reservation',
        'inventories': inventories,
    })


@login_required
def my_requests_view(request):
    """
    Shows all requests submitted by the logged-in user only.
    Users cannot access another user's requests.
    """
    status_filter = request.GET.get('status', '').strip()
    requests_qs = BloodRequest.objects.filter(user=request.user).order_by('-created_at')

    if status_filter:
        requests_qs = requests_qs.filter(status=status_filter)

    paginator = Paginator(requests_qs, 10)
    page_number = request.GET.get('page')
    requests_page = paginator.get_page(page_number)

    return render(request, 'blood_bank/my_requests.html', {
        'title': 'My Blood Requests',
        'requests_page': requests_page,
        'status_filter': status_filter,
        'statuses': BloodRequest.STATUS_CHOICES,
    })


@login_required
def track_request_view(request, reference):
    """
    Visual timeline tracker for a blood request.
    Strict permission check: users can only view their own requests unless admin.
    """
    if request.user.is_blood_admin:
        blood_request = get_object_or_404(BloodRequest, reference=reference)
    else:
        blood_request = get_object_or_404(BloodRequest, reference=reference, user=request.user)

    reservation = getattr(blood_request, 'reservation', None)

    # Timeline status progression indicator
    timeline_steps = [
        {'id': 'PENDING', 'label': 'Submitted', 'desc': 'Request received in system'},
        {'id': 'UNDER_REVIEW', 'label': 'Clinical Review', 'desc': 'Staff verifying availability'},
        {'id': 'ACCEPTED_RESERVED', 'label': 'Accepted & Reserved', 'desc': 'Unique token generated'},
        {'id': 'CHECKED_IN', 'label': 'Counter Check-In', 'desc': 'Requester arrived at blood bank'},
        {'id': 'ISSUED', 'label': 'Blood Issued', 'desc': 'Verification complete & blood handed over'},
    ]

    context = {
        'title': f"Track Request #{blood_request.reference}",
        'request_obj': blood_request,
        'reservation': reservation,
        'timeline_steps': timeline_steps,
    }
    return render(request, 'blood_bank/track_request.html', context)


@login_required
def my_token_view(request):
    """
    Displays the active tokens and reservations for the logged-in user.
    """
    InventoryReservationService.cleanup_expired_reservations()

    active_reservations = Reservation.objects.filter(
        request__user=request.user,
        status__in=['ACTIVE', 'CHECKED_IN']
    ).order_by('-created_at')

    past_reservations = Reservation.objects.filter(
        request__user=request.user
    ).exclude(status__in=['ACTIVE', 'CHECKED_IN']).order_by('-created_at')[:10]

    return render(request, 'blood_bank/my_token.html', {
        'title': 'My Collection Tokens',
        'active_reservations': active_reservations,
        'past_reservations': past_reservations,
    })


@login_required
def cancel_request_user_view(request, reference):
    """
    Allows a user to cancel their own request if not yet issued.
    """
    blood_request = get_object_or_404(BloodRequest, reference=reference, user=request.user)

    if blood_request.status in ['ISSUED', 'CHECKED_IN']:
        messages.error(request, "This request is already checked-in or issued and cannot be cancelled online.")
        return redirect('blood_bank:track_request', reference=reference)

    if request.method == 'POST':
        reason = request.POST.get('reason', 'Cancelled by requester')
        if hasattr(blood_request, 'reservation') and blood_request.reservation.status == 'ACTIVE':
            InventoryReservationService.cancel_reservation(blood_request.reservation, request.user, reason)
        else:
            blood_request.status = 'CANCELLED'
            blood_request.admin_notes = f"Cancelled by user: {reason}"
            blood_request.save()

        messages.info(request, f"Request #{blood_request.reference} has been cancelled.")
        return redirect('blood_bank:my_requests')

    return render(request, 'blood_bank/cancel_request_confirm.html', {
        'request_obj': blood_request,
        'title': f"Cancel Request #{blood_request.reference}"
    })


# ==========================================
# ADMINISTRATOR FACING VIEWS
# ==========================================

def _require_admin(view_func):
    """Decorator to enforce admin/staff role on views"""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not request.user.is_blood_admin:
            messages.error(request, "Access restricted. Administrator privileges required.")
            return redirect('accounts:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


@_require_admin
def admin_dashboard_view(request):
    InventoryReservationService.ensure_blood_groups_exist()
    InventoryReservationService.cleanup_expired_reservations()

    # Summary metrics
    total_users = User.objects.filter(role='USER').count()
    all_requests = BloodRequest.objects.all()
    total_requests = all_requests.count()
    pending_requests = all_requests.filter(status='PENDING').count()
    under_review_requests = all_requests.filter(status='UNDER_REVIEW').count()
    accepted_reservations = all_requests.filter(status='ACCEPTED_RESERVED').count()

    inventories = BloodInventory.objects.all().order_by('blood_group')
    total_physical = sum(i.physical_units for i in inventories)
    total_reserved = sum(i.active_reserved_units for i in inventories)
    total_available = sum(i.available_units for i in inventories)
    total_issued = BloodIssueRecord.objects.aggregate(total=Sum('units_issued'))['total'] or 0

    recent_requests = all_requests.order_by('-created_at')[:8]
    active_reservations = Reservation.objects.filter(status__in=['ACTIVE', 'CHECKED_IN']).order_by('-created_at')[:6]

    context = {
        'title': 'Administrator Overview',
        'total_users': total_users,
        'total_requests': total_requests,
        'pending_requests': pending_requests,
        'under_review_requests': under_review_requests,
        'accepted_reservations': accepted_reservations,
        'total_physical': total_physical,
        'total_reserved': total_reserved,
        'total_available': total_available,
        'total_issued': total_issued,
        'inventories': inventories,
        'recent_requests': recent_requests,
        'active_reservations': active_reservations,
    }
    return render(request, 'dashboard/admin_dashboard.html', context)


@_require_admin
def admin_inventory_view(request):
    """
    Inventory management interface:
    Update physical stock and storage capacity for each blood group.
    """
    InventoryReservationService.ensure_blood_groups_exist()
    InventoryReservationService.cleanup_expired_reservations()

    if request.method == 'POST':
        form = AdminStockUpdateForm(request.POST)
        if form.is_valid():
            b_group = form.cleaned_data['blood_group']
            phys_units = form.cleaned_data['physical_units']
            cap = form.cleaned_data['configured_capacity']
            reason = form.cleaned_data['reason']

            try:
                InventoryReservationService.update_inventory_stock(
                    blood_group=b_group,
                    new_physical_units=phys_units,
                    configured_capacity=cap,
                    admin_user=request.user,
                    reason=reason
                )
                messages.success(request, f"Successfully updated stock for {b_group} to {phys_units} units (Capacity: {cap}).")
                return redirect('blood_bank:admin_inventory')
            except ValidationError as e:
                messages.error(request, str(e.message if hasattr(e, 'message') else e))
        else:
            messages.error(request, "Invalid input data. Please check fields.")
    else:
        form = AdminStockUpdateForm()

    inventories = BloodInventory.objects.all().order_by('blood_group')
    recent_audits = StockAuditLog.objects.all().order_by('-timestamp')[:8]

    return render(request, 'dashboard/admin_inventory.html', {
        'title': 'Manage Blood Stock',
        'inventories': inventories,
        'form': form,
        'recent_audits': recent_audits,
    })


@_require_admin
def admin_requests_view(request):
    """
    Search and filter all blood requests.
    """
    status_filter = request.GET.get('status', '').strip()
    blood_group_filter = request.GET.get('blood_group', '').strip()
    urgency_filter = request.GET.get('urgency', '').strip()
    search_query = request.GET.get('q', '').strip()

    requests_qs = BloodRequest.objects.all().order_by('-created_at')

    if status_filter:
        requests_qs = requests_qs.filter(status=status_filter)
    if blood_group_filter:
        requests_qs = requests_qs.filter(blood_group=blood_group_filter)
    if urgency_filter:
        requests_qs = requests_qs.filter(urgency=urgency_filter)
    if search_query:
        requests_qs = requests_qs.filter(
            Q(reference__icontains=search_query) |
            Q(requester_name__icontains=search_query) |
            Q(patient_name__icontains=search_query) |
            Q(contact_number__icontains=search_query) |
            Q(hospital_name__icontains=search_query)
        )

    paginator = Paginator(requests_qs, 15)
    page_number = request.GET.get('page')
    requests_page = paginator.get_page(page_number)

    return render(request, 'dashboard/admin_requests.html', {
        'title': 'All Blood Requests',
        'requests_page': requests_page,
        'status_filter': status_filter,
        'blood_group_filter': blood_group_filter,
        'urgency_filter': urgency_filter,
        'search_query': search_query,
        'statuses': BloodRequest.STATUS_CHOICES,
        'blood_groups': BLOOD_GROUP_KEYS,
        'total_count': requests_qs.count(),
    })


@_require_admin
def admin_request_detail_view(request, reference):
    """
    Detailed request view for admin:
    - View patient and hospital details
    - View current recorded availability for the requested group
    - Action: Accept & Reserve
    - Action: Reject with reason
    - Action: Mark Under Review / Contacted
    """
    InventoryReservationService.cleanup_expired_reservations()
    blood_request = get_object_or_404(BloodRequest, reference=reference)
    inventory = BloodInventory.objects.filter(blood_group=blood_request.blood_group).first()
    reservation = getattr(blood_request, 'reservation', None)

    return render(request, 'dashboard/admin_request_detail.html', {
        'title': f"Request Details #{blood_request.reference}",
        'request_obj': blood_request,
        'inventory': inventory,
        'reservation': reservation,
    })


@_require_admin
def admin_approve_request_view(request, reference):
    if request.method != 'POST':
        return redirect('blood_bank:admin_request_detail', reference=reference)

    blood_request = get_object_or_404(BloodRequest, reference=reference)
    try:
        reservation = InventoryReservationService.approve_and_reserve_request(
            blood_request=blood_request,
            admin_user=request.user
        )
        messages.success(
            request,
            f"Request #{blood_request.reference} approved successfully! "
            f"Token generated: {reservation.token}. {reservation.units_reserved} unit(s) reserved."
        )
    except ValidationError as e:
        messages.error(request, str(e.message if hasattr(e, 'message') else e))

    return redirect('blood_bank:admin_request_detail', reference=reference)


@_require_admin
def admin_reject_request_view(request, reference):
    if request.method != 'POST':
        return redirect('blood_bank:admin_request_detail', reference=reference)

    blood_request = get_object_or_404(BloodRequest, reference=reference)
    rejection_reason = request.POST.get('rejection_reason', 'Insufficient inventory / clinical restriction')

    try:
        InventoryReservationService.reject_request(
            blood_request=blood_request,
            admin_user=request.user,
            rejection_reason=rejection_reason
        )
        messages.warning(request, f"Request #{blood_request.reference} was rejected. Requester notified.")
    except Exception as e:
        messages.error(request, f"Error rejecting request: {e}")

    return redirect('blood_bank:admin_request_detail', reference=reference)


@_require_admin
def admin_update_status_view(request, reference):
    """Admin updates status to UNDER_REVIEW or CONTACTED"""
    if request.method != 'POST':
        return redirect('blood_bank:admin_request_detail', reference=reference)

    blood_request = get_object_or_404(BloodRequest, reference=reference)
    new_status = request.POST.get('status')
    notes = request.POST.get('notes', '')

    if new_status in ['UNDER_REVIEW', 'CONTACTED']:
        blood_request.status = new_status
        if notes:
            blood_request.admin_notes = f"{notes} (Updated by {request.user.username})"
        blood_request.save()

        Notification.objects.create(
            user=blood_request.user,
            title="Blood Request Status Updated",
            message=f"Your request {blood_request.reference} status is now: {blood_request.get_status_display()}.",
            notification_type='REQUEST_UPDATE'
        )
        messages.success(request, f"Request status updated to {blood_request.get_status_display()}.")

    return redirect('blood_bank:admin_request_detail', reference=reference)


@_require_admin
def admin_reservations_view(request):
    """
    Lists all reservations with filter and status.
    Provides one-click action to release expired reservations.
    """
    InventoryReservationService.cleanup_expired_reservations()

    status_filter = request.GET.get('status', '').strip()
    reservations_qs = Reservation.objects.all().order_by('-created_at')

    if status_filter:
        reservations_qs = reservations_qs.filter(status=status_filter)

    paginator = Paginator(reservations_qs, 15)
    page_number = request.GET.get('page')
    reservations_page = paginator.get_page(page_number)

    return render(request, 'dashboard/admin_reservations.html', {
        'title': 'Token Reservations Management',
        'reservations_page': reservations_page,
        'status_filter': status_filter,
        'statuses': Reservation.STATUS_CHOICES,
    })


@_require_admin
def admin_verify_token_view(request):
    """
    Token Verification at Blood Bank:
    Admin inputs token. System validates existence, expiry, status.
    Option to Mark Checked-In or Proceed to Issue.
    """
    reservation = None
    outcome = None
    outcome_message = None
    searched_token = request.GET.get('token', '').strip()

    if searched_token:
        reservation, outcome, outcome_message = InventoryReservationService.check_in_token(
            token_string=searched_token,
            admin_user=request.user
        )
        if outcome == 'VALID_CHECKED_IN':
            messages.success(request, outcome_message)
        elif outcome in ['INVALID_TOKEN', 'EXPIRED', 'CANCELLED', 'ALREADY_ISSUED']:
            messages.warning(request, outcome_message)

    form = TokenVerificationForm(initial={'token': searched_token} if searched_token else None)

    return render(request, 'dashboard/admin_verify_token.html', {
        'title': 'Token Verification Counter',
        'form': form,
        'reservation': reservation,
        'outcome': outcome,
        'outcome_message': outcome_message,
        'searched_token': searched_token,
    })


@_require_admin
def admin_issue_blood_view(request, token):
    """
    Actual physical blood issue stage:
    Requires Doctor's Prescription verified, Photo ID verified, Cross-Matching completed.
    Decrements physical inventory exactly once atomically.
    """
    reservation = get_object_or_404(Reservation, token=token)

    if reservation.status == 'CONSUMED_ISSUED':
        messages.error(request, "Blood has already been issued for this token. Duplicate issuance is prohibited.")
        return redirect('blood_bank:admin_issue_records')

    if request.method == 'POST':
        form = BloodIssueConfirmationForm(request.POST)
        if form.is_valid():
            prescription_ok = form.cleaned_data['prescription_verified']
            id_ok = form.cleaned_data['id_proof_verified']
            crossmatch_ok = form.cleaned_data['compatibility_checked']
            notes = form.cleaned_data['notes']

            try:
                issue_record = InventoryReservationService.issue_blood(
                    reservation=reservation,
                    admin_user=request.user,
                    prescription_verified=prescription_ok,
                    id_proof_verified=id_ok,
                    compatibility_checked=crossmatch_ok,
                    notes=notes
                )
                messages.success(
                    request,
                    f"Blood issue successful! {issue_record.units_issued} unit(s) of {issue_record.blood_group} "
                    f"issued for patient {issue_record.patient_name}. Physical inventory decremented."
                )
                return redirect('blood_bank:admin_issue_records')
            except ValidationError as e:
                messages.error(request, str(e.message if hasattr(e, 'message') else e))
    else:
        form = BloodIssueConfirmationForm()

    return render(request, 'dashboard/admin_issue_confirm.html', {
        'title': f"Record Blood Issue: {reservation.token}",
        'reservation': reservation,
        'form': form,
    })


@_require_admin
def admin_issue_records_view(request):
    """
    Historical log of all actual blood units physically issued.
    """
    records_qs = BloodIssueRecord.objects.all().order_by('-issued_at')
    search_query = request.GET.get('q', '').strip()

    if search_query:
        records_qs = records_qs.filter(
            Q(token__icontains=search_query) |
            Q(patient_name__icontains=search_query) |
            Q(hospital_name__icontains=search_query) |
            Q(request_reference__icontains=search_query)
        )

    paginator = Paginator(records_qs, 15)
    page_number = request.GET.get('page')
    records_page = paginator.get_page(page_number)

    total_units_issued = records_qs.aggregate(total=Sum('units_issued'))['total'] or 0

    return render(request, 'dashboard/admin_issue_records.html', {
        'title': 'Blood Issue Records',
        'records_page': records_page,
        'search_query': search_query,
        'total_units_issued': total_units_issued,
    })


@_require_admin
def admin_audit_log_view(request):
    """
    Shows audit logs for all stock modifications.
    """
    audits_qs = StockAuditLog.objects.all().order_by('-timestamp')
    blood_group_filter = request.GET.get('blood_group', '').strip()

    if blood_group_filter:
        audits_qs = audits_qs.filter(blood_group=blood_group_filter)

    paginator = Paginator(audits_qs, 20)
    page_number = request.GET.get('page')
    audits_page = paginator.get_page(page_number)

    return render(request, 'dashboard/admin_audit_log.html', {
        'title': 'Stock Audit History',
        'audits_page': audits_page,
        'blood_group_filter': blood_group_filter,
        'blood_groups': BLOOD_GROUP_KEYS,
    })


@_require_admin
def admin_reports_view(request):
    """
    Reports and analytics:
    - Requests by blood group
    - Request status breakdown
    - Physical vs Reserved vs Available stock
    - Daily/monthly request stats
    """
    inventories = BloodInventory.objects.all().order_by('blood_group')
    
    # Request count by blood group
    requests_by_group = []
    for bg in BLOOD_GROUP_KEYS:
        count = BloodRequest.objects.filter(blood_group=bg).count()
        issued = BloodIssueRecord.objects.filter(blood_group=bg).aggregate(total=Sum('units_issued'))['total'] or 0
        requests_by_group.append({
            'group': bg,
            'request_count': count,
            'issued_units': issued,
        })

    # Status counts
    status_counts = BloodRequest.objects.values('status').annotate(total=Count('id'))
    status_map = {item['status']: item['total'] for item in status_counts}

    # Total metrics
    total_physical = sum(i.physical_units for i in inventories)
    total_reserved = sum(i.active_reserved_units for i in inventories)
    total_available = sum(i.available_units for i in inventories)
    total_issued = BloodIssueRecord.objects.aggregate(total=Sum('units_issued'))['total'] or 0

    return render(request, 'dashboard/admin_reports.html', {
        'title': 'Reports & Analytics',
        'inventories': inventories,
        'requests_by_group': requests_by_group,
        'status_map': status_map,
        'total_physical': total_physical,
        'total_reserved': total_reserved,
        'total_available': total_available,
        'total_issued': total_issued,
    })
