from django.urls import path
from . import views

app_name = 'blood_bank'

urlpatterns = [
    # User routes
    path('availability/', views.availability_view, name='availability'),
    path('request/', views.request_blood_view, name='request_blood'),
    path('my-requests/', views.my_requests_view, name='my_requests'),
    path('track/<str:reference>/', views.track_request_view, name='track_request'),
    path('my-tokens/', views.my_token_view, name='my_tokens'),
    path('cancel/<str:reference>/', views.cancel_request_user_view, name='cancel_request'),

    # Admin routes
    path('admin/dashboard/', views.admin_dashboard_view, name='admin_dashboard'),
    path('admin/inventory/', views.admin_inventory_view, name='admin_inventory'),
    path('admin/requests/', views.admin_requests_view, name='admin_requests'),
    path('admin/requests/<str:reference>/', views.admin_request_detail_view, name='admin_request_detail'),
    path('admin/requests/<str:reference>/approve/', views.admin_approve_request_view, name='admin_approve_request'),
    path('admin/requests/<str:reference>/reject/', views.admin_reject_request_view, name='admin_reject_request'),
    path('admin/requests/<str:reference>/status/', views.admin_update_status_view, name='admin_update_status'),
    path('admin/reservations/', views.admin_reservations_view, name='admin_reservations'),
    path('admin/verify-token/', views.admin_verify_token_view, name='admin_verify_token'),
    path('admin/issue/<str:token>/', views.admin_issue_blood_view, name='admin_issue_blood'),
    path('admin/issues/', views.admin_issue_records_view, name='admin_issue_records'),
    path('admin/audit/', views.admin_audit_log_view, name='admin_audit_log'),
    path('admin/reports/', views.admin_reports_view, name='admin_reports'),
]
