from django.contrib import admin
from .models import Item


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ["id", "organization", "created_by", "created_at", "details_preview"]
    list_filter = ["organization", "created_at"]
    search_fields = ["created_by__email", "organization__name"]
    readonly_fields = ["created_at"]

    def details_preview(self, obj):
        """Show a short preview of the JSON details field."""
        text = str(obj.details)
        return text[:80] + "..." if len(text) > 80 else text
    details_preview.short_description = "Details"