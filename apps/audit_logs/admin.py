from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "organization", "actor", "action", "details_preview"]
    list_filter = ["action", "organization", "created_at"]
    search_fields = ["actor__email", "organization__name", "action"]
    readonly_fields = ["organization", "actor", "action", "details", "created_at"]

    # Audit logs should NEVER be added or deleted from admin
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def details_preview(self, obj):
        text = str(obj.details)
        return text[:80] + "..." if len(text) > 80 else text
    details_preview.short_description = "Details"