from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.forms import PasswordChangeForm
from django.db.models import Q
from django.core.paginator import Paginator

from .forms import UserRegistrationForm, UserLoginForm, UserProfileUpdateForm
from .models import User

def register_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f"Welcome to Vita Blood Bank, {user.full_name or user.username}! Your account has been created. Please log in.")
            return redirect('accounts:login')
        else:
            messages.error(request, "Please correct the errors below to complete your registration.")
    else:
        form = UserRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form, 'title': 'Register Account'})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = UserLoginForm(request.POST)
        if form.is_valid():
            identifier = form.cleaned_data['username_or_email'].strip()
            password = form.cleaned_data['password']

            # Lookup by username or email
            user_obj = User.objects.filter(Q(username__iexact=identifier) | Q(email__iexact=identifier)).first()
            if user_obj:
                user = authenticate(request, username=user_obj.username, password=password)
            else:
                user = None

            if user is not None:
                login(request, user)
                messages.success(request, f"Welcome back, {user.full_name or user.username}!")
                next_url = request.GET.get('next')
                if next_url:
                    return redirect(next_url)
                if user.is_blood_admin:
                    return redirect('blood_bank:admin_dashboard')
                return redirect('accounts:dashboard')
            else:
                messages.error(request, "Invalid username/email or password. Please try again.")
    else:
        form = UserLoginForm()

    return render(request, 'accounts/login.html', {'form': form, 'title': 'Account Login'})


def logout_view(request):
    logout(request)
    messages.info(request, "You have been safely logged out of Vita Blood Bank.")
    return redirect('core:home')


@login_required
def dashboard_view(request):
    """
    Central dispatcher:
    If admin -> redirect to admin dashboard
    If regular user -> show full user dashboard with cards and sections
    """
    if request.user.is_blood_admin:
        return redirect('blood_bank:admin_dashboard')

    user = request.user
    
    # Import models here to avoid circular imports
    from apps.blood_bank.models import BloodInventory, BloodRequest, Reservation
    from apps.notifications.models import Notification

    # Summary counts for user
    all_inventories = BloodInventory.objects.all().order_by('blood_group')
    total_groups = all_inventories.count()
    available_groups = sum(1 for inv in all_inventories if inv.is_configured and inv.available_units > 0)
    
    user_requests = BloodRequest.objects.filter(user=user).order_by('-created_at')
    my_total_requests = user_requests.count()
    my_pending_requests = user_requests.filter(status='PENDING').count()
    my_accepted_reservations = user_requests.filter(status='ACCEPTED_RESERVED').count()
    
    # Active tokens
    active_reservations = Reservation.objects.filter(request__user=user, status='ACTIVE').order_by('-created_at')
    active_tokens_count = active_reservations.count()

    recent_requests = user_requests[:5]
    recent_notifications = Notification.objects.filter(user=user).order_by('-created_at')[:5]

    context = {
        'title': 'My Dashboard',
        'total_groups': total_groups,
        'available_groups': available_groups,
        'my_total_requests': my_total_requests,
        'my_pending_requests': my_pending_requests,
        'my_accepted_reservations': my_accepted_reservations,
        'active_tokens_count': active_tokens_count,
        'recent_requests': recent_requests,
        'recent_notifications': recent_notifications,
        'active_reservations': active_reservations,
        'inventories': all_inventories,
    }
    return render(request, 'dashboard/user_dashboard.html', context)


@login_required
def profile_view(request):
    user = request.user
    if request.method == 'POST':
        form = UserProfileUpdateForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile information has been updated successfully.")
            return redirect('accounts:profile')
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = UserProfileUpdateForm(instance=user)

    return render(request, 'accounts/profile.html', {'form': form, 'title': 'My Profile'})


@login_required
def change_password_view(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Keep user logged in
            messages.success(request, "Your password was successfully updated!")
            return redirect('accounts:profile')
        else:
            messages.error(request, "Please correct the password errors below.")
    else:
        form = PasswordChangeForm(request.user)

    return render(request, 'accounts/change_password.html', {'form': form, 'title': 'Change Password'})


@login_required
def admin_users_list_view(request):
    """Admin view to see registered users"""
    if not request.user.is_blood_admin:
        messages.error(request, "Access denied. Administrator privileges required.")
        return redirect('accounts:dashboard')

    search_query = request.GET.get('q', '').strip()
    role_filter = request.GET.get('role', '').strip()

    users_qs = User.objects.all().order_by('-date_joined')
    if search_query:
        users_qs = users_qs.filter(
            Q(username__icontains=search_query) |
            Q(full_name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(phone_number__icontains=search_query) |
            Q(city__icontains=search_query)
        )
    if role_filter:
        users_qs = users_qs.filter(role=role_filter)

    paginator = Paginator(users_qs, 15)
    page_number = request.GET.get('page')
    users_page = paginator.get_page(page_number)

    context = {
        'title': 'Registered Users',
        'users_page': users_page,
        'search_query': search_query,
        'role_filter': role_filter,
        'total_count': users_qs.count()
    }
    return render(request, 'dashboard/admin_users.html', context)
