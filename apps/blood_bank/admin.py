from django.contrib import admin
from .models import BloodInventory, BloodRequest, Reservation, BloodIssueRecord, StockAuditLog

@admin.register(BloodInventory)
class BloodInventoryAdmin(admin.ModelAdmin):
    list_display = ('blood_group', 'physical_units', 'configured_capacity', 'is_configured', 'last_updated_at', 'last_updated_by')
    list_filter = ('is_configured', 'blood_group')
    search_fields = ('blood_group',)

@admin.register(BloodRequest)
class BloodRequestAdmin(admin.ModelAdmin):
    list_display = ('reference', 'requester_name', 'patient_name', 'blood_group', 'units_requested', 'urgency', 'status', 'created_at')
    list_filter = ('status', 'blood_group', 'urgency', 'created_at')
    search_fields = ('reference', 'requester_name', 'patient_name', 'hospital_name', 'contact_number')
    readonly_fields = ('reference', 'created_at', 'updated_at')

@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ('token', 'request', 'units_reserved', 'status', 'created_at', 'expires_at')
    list_filter = ('status', 'created_at')
    search_fields = ('token', 'request__reference', 'request__requester_name')

@admin.register(BloodIssueRecord)
class BloodIssueRecordAdmin(admin.ModelAdmin):
    list_display = ('token', 'request_reference', 'blood_group', 'units_issued', 'patient_name', 'authorized_by', 'issued_at')
    list_filter = ('blood_group', 'issued_at')
    search_fields = ('token', 'request_reference', 'patient_name', 'hospital_name')

@admin.register(StockAuditLog)
class StockAuditLogAdmin(admin.ModelAdmin):
    list_display = ('blood_group', 'previous_physical_units', 'new_physical_units', 'change_type', 'changed_by', 'timestamp')
    list_filter = ('change_type', 'blood_group', 'timestamp')
    search_fields = ('blood_group', 'change_reason')
