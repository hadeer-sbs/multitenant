"""
RBAC Permissions

RBAC = Role-Based Access Control.
Instead of hardcoding permission checks in every view, we create reusable
Permission classes that views declare via permission_classes = [...].

DRF permission classes must implement has_permission() and/or has_object_permission().

Pattern used here:
  - IsOrgAdmin   → user must be an Admin of the org in the URL
  - IsOrgMember  → user must be at least a Member (Admin OR Member)
"""
from rest_framework.permissions import BasePermission
from apps.organizations.models import Membership


def get_membership(user, org_id):
    """Helper: fetch the Membership row for this user+org, or None."""
    if not user or not user.is_authenticated:
        return None
    return Membership.objects.filter(
        user=user,
        organization_id=org_id,
    ).select_related("organization").first()


class IsOrgAdmin(BasePermission):
    """
    Allow access ONLY if the requesting user has 'admin' role in the
    organization specified by the URL kwarg 'org_id' or 'id'.
    """
    message = "You must be an Admin of this organization."

    def has_permission(self, request, view):
        # Get org_id from URL kwargs (handles both 'id' and 'org_id')
        org_id = view.kwargs.get("org_id") or view.kwargs.get("id")
        if not org_id:
            return False
        membership = get_membership(request.user, org_id)
        return membership is not None and membership.role == Membership.Role.ADMIN


class IsOrgMember(BasePermission):
    """
    Allow access if user is either Admin OR Member of the organization.
    """
    message = "You must be a member of this organization."

    def has_permission(self, request, view):
        org_id = view.kwargs.get("org_id") or view.kwargs.get("id")
        if not org_id:
            return False
        membership = get_membership(request.user, org_id)
        return membership is not None  # any role is fine