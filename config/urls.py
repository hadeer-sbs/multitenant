"""
Main URL Configuration — Root router for the entire project

All requests come here first, then Django forwards them
to the correct app based on the URL prefix.

URL Structure:
  /auth/...          → apps.authentication.urls
  /organizations/... → apps.organizations.urls
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    # Django built-in admin panel at /admin/
    path("admin/", admin.site.urls),

    # Authentication endpoints:
    # POST /auth/register
    # POST /auth/login
    # POST /auth/refresh
    path("auth/", include("apps.authentication.urls")),

    # Organization endpoints:
    # POST   /organizations/
    # POST   /organizations/{id}/user
    # GET    /organizations/{id}/users
    # GET    /organizations/{id}/users/search
    # POST   /organizations/{id}/item
    # GET    /organizations/{id}/items
    # GET    /organizations/{id}/audit-logs
    # POST   /organizations/{id}/audit-logs/ask
    path("organizations/", include("apps.organizations.urls")),
]