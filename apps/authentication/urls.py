"""
Authentication URL patterns

These are mounted under /auth/ in config/urls.py
So the full URLs are:
  POST /auth/register  → RegisterView
  POST /auth/login     → LoginView
  POST /auth/refresh   → TokenRefreshView (built into simplejwt)
"""
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from apps.authentication.views import RegisterView, LoginView

urlpatterns = [
    path("register", RegisterView.as_view(), name="auth-register"),
    path("login", LoginView.as_view(), name="auth-login"),
    path("refresh", TokenRefreshView.as_view(), name="auth-refresh"),
]