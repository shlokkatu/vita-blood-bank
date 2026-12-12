from django.contrib import admin
from .models import CustomerSupportTicket

@admin.register(CustomerSupportTicket)
class CustomerSupportTicketAdmin(admin.ModelAdmin):
    list_display = ('ticket_id', 'user', 'subject', 'category', 'status', 'created_at', 'responded_at')
    list_filter = ('category', 'status', 'created_at')
    search_fields = ('ticket_id', 'subject', 'message', 'user__username')
