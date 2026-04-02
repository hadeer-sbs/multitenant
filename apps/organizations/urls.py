"""
Organization URL patterns

These are mounted under /organizations/ in config/urls.py
So the full URLs are:
  POST /organizations/                          → CreateOrganizationView
  POST /organizations/{id}/user                 → InviteUserView
  GET  /organizations/{id}/users                → ListOrgUsersView
  GET  /organizations/{id}/users/search?q=...   → SearchOrgUsersView
  POST /organizations/{id}/item                 → CreateItemView
  GET  /organizations/{id}/items                → ListItemsView
  GET  /organizations/{id}/audit-logs           → AuditLogListView
  POST /organizations/{id}/audit-logs/ask       → ChatbotView
"""
from django.urls import path
from apps.organizations.views import (
    CreateOrganizationView,
    InviteUserView,
    ListOrgUsersView,
    SearchOrgUsersView,
    CreateItemView,
    ListItemsView,
    AuditLogListView,
)
from apps.chatbot.views import ChatbotView

urlpatterns = [
    # POST /organizations/
    path("", CreateOrganizationView.as_view(), name="org-create"),

    # POST /organizations/{id}/user
    path("<int:id>/user", InviteUserView.as_view(), name="org-invite-user"),

    # GET /organizations/{id}/users
    path("<int:id>/users", ListOrgUsersView.as_view(), name="org-list-users"),

    # GET /organizations/{id}/users/search?q=keyword
    path("<int:id>/users/search", SearchOrgUsersView.as_view(), name="org-search-users"),

    # POST /organizations/{id}/item
    path("<int:id>/item", CreateItemView.as_view(), name="org-create-item"),

    # GET /organizations/{id}/items
    path("<int:id>/items", ListItemsView.as_view(), name="org-list-items"),

    # GET /organizations/{id}/audit-logs
    path("<int:id>/audit-logs", AuditLogListView.as_view(), name="org-audit-logs"),

    # POST /organizations/{id}/audit-logs/ask
    path("<int:id>/audit-logs/ask", ChatbotView.as_view(), name="org-chatbot" ),
]