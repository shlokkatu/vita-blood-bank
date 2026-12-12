from django.urls import path
from . import views

app_name = 'support'

urlpatterns = [
    path('', views.ticket_list_view, name='list'),
    path('new/', views.create_ticket_view, name='create'),
    path('ticket/<str:ticket_id>/', views.ticket_detail_view, name='ticket_detail'),
    path('admin/tickets/', views.admin_tickets_list_view, name='admin_tickets'),
]
