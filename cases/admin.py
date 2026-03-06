from django.contrib import admin
from .models import (
    Customer, InterventionType, Case, SiteIntervention,
    InterventionMedia, CaseAttachment, Notification, AIJobQueue, AuditLog,
)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'contact_email', 'contact_phone', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'code', 'contact_email')
    readonly_fields = ('id', 'created_at')


@admin.register(InterventionType)
class InterventionTypeAdmin(admin.ModelAdmin):
    list_display = ('label', 'code', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('label', 'code')


@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    list_display = ('case_number', 'title', 'status', 'priority', 'customer', 'case_manager', 'created_at')
    list_filter = ('status', 'priority', 'intervention_type', 'source')
    search_fields = ('case_number', 'title', 'site_address')
    readonly_fields = ('id', 'case_number', 'created_at', 'updated_at')
    date_hierarchy = 'created_at'
    fieldsets = (
        ('Identification', {'fields': ('id', 'case_number', 'status', 'priority', 'source')}),
        ('Case Details', {'fields': ('title', 'description', 'intervention_type', 'incident_date')}),
        ('Parties', {'fields': ('customer', 'customer_contact', 'case_manager')}),
        ('Location', {'fields': ('site_address', 'site_lat', 'site_lng')}),
        ('SLA', {'fields': ('estimated_duration', 'sla_deadline')}),
        ('Closure', {'fields': ('closed_at', 'closure_notes'), 'classes': ('collapse',)}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )


@admin.register(SiteIntervention)
class SiteInterventionAdmin(admin.ModelAdmin):
    list_display = ('id', 'case', 'field_technician', 'status', 'scheduled_at', 'outcome')
    list_filter = ('status', 'outcome')
    search_fields = ('case__case_number', 'field_technician__email')
    readonly_fields = ('id', 'assigned_at', 'created_at')
    date_hierarchy = 'scheduled_at'


@admin.register(InterventionMedia)
class InterventionMediaAdmin(admin.ModelAdmin):
    list_display = ('original_filename', 'media_type', 'site_intervention', 'sync_status', 'acquired_at')
    list_filter = ('media_type', 'sync_status')
    search_fields = ('original_filename', 'ai_classification')
    readonly_fields = ('id',)


@admin.register(CaseAttachment)
class CaseAttachmentAdmin(admin.ModelAdmin):
    list_display = ('filename', 'case', 'uploaded_by', 'size_bytes', 'uploaded_at')
    readonly_fields = ('id', 'uploaded_at')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'recipient', 'is_read', 'sent_at')
    list_filter = ('is_read',)
    readonly_fields = ('id', 'sent_at')


@admin.register(AIJobQueue)
class AIJobQueueAdmin(admin.ModelAdmin):
    list_display = ('id', 'media', 'status', 'created_at', 'updated_at')
    list_filter = ('status',)
    readonly_fields = ('id', 'created_at', 'updated_at')


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'user', 'action', 'model_name', 'object_id', 'ip_address')
    list_filter = ('action', 'model_name')
    search_fields = ('user__email', 'object_id')
    readonly_fields = ('id', 'timestamp')
    date_hierarchy = 'timestamp'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
