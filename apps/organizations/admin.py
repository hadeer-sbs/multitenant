from django.contrib import admin
from .models import Organization, Membership


class MembershipInline(admin.TabularInline):
    """Shows members directly inside the Organization page."""
    model = Membership
    extra = 0
    readonly_fields = ["joined_at"]
    fields = ["user", "role", "joined_at"]


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ["name", "created_by", "member_count", "created_at"]
    list_filter = ["created_at"]
    search_fields = ["name", "created_by__email"]
    readonly_fields = ["created_at"]
    inlines = [MembershipInline]

    def member_count(self, obj):
        return obj.memberships.count()
    member_count.short_description = "Members"


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ["user", "organization", "role", "joined_at"]
    list_filter = ["role", "joined_at"]
    search_fields = ["user__email", "organization__name"]
    readonly_fields = ["joined_at", "search_vector"]