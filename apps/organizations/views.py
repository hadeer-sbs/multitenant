"""
Organization API Views

Endpoints:
  POST   /organization                          → create org
  POST   /organizations/{id}/user               → invite user (admin only)
  GET    /organizations/{id}/users              → list users (admin only, paginated)
  GET    /organizations/{id}/users/search?q=.. → full-text search (admin only)
  POST   /organizations/{id}/item               → create item
  GET    /organizations/{id}/item               → list items
  GET    /organizations/{id}/audit-logs         → view audit logs (admin only)
  POST   /organizations/{id}/audit-logs/ask     → AI chatbot (admin only)
"""
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.pagination import LimitOffsetPagination

from django.contrib.postgres.search import SearchQuery, SearchVector, SearchRank

from apps.organizations.models import Organization, Membership
from apps.organizations.serializers import (
    OrganizationCreateSerializer,
    InviteUserSerializer,
    MemberSerializer,
)
from apps.organizations.permissions import IsOrgAdmin, IsOrgMember
from apps.authentication.models import User
from apps.audit_logs.models import AuditLog
from apps.audit_logs.serializers import AuditLogSerializer
from apps.items.models import Item
from apps.items.serializers import ItemCreateSerializer, ItemSerializer
from django.contrib.postgres.search import SearchVector
from django.db.models.functions import Concat
from django.db.models import Value


class CreateOrganizationView(APIView):
    """
    POST /organization

    Any authenticated user can create an organization.
    The creator automatically becomes an Admin of that org.

    We use transaction.atomic() to ensure BOTH the org AND the membership
    are created together — if one fails, both are rolled back.
    """

    def post(self, request):
        serializer = OrganizationCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            # 1. Create the organization
            org = Organization.objects.create(
                name=serializer.validated_data["org_name"],
                created_by=request.user,
            )

            # 2. Auto-assign creator as Admin
            Membership.objects.create(
                user=request.user,
                organization=org,
                role=Membership.Role.ADMIN,
            )

            # 3. Write audit log
            AuditLog.objects.create(
                organization=org,
                actor=request.user,
                action="organization_created",
                details={"org_name": org.name},
            )

        return Response({"org_id": org.id}, status=status.HTTP_201_CREATED)


class InviteUserView(APIView):
    """
    POST /organizations/{id}/user
    Admin only — invite an existing user to the organization.
    """
    permission_classes = [IsOrgAdmin]

    def post(self, request, id):
        serializer = InviteUserSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        user_to_invite = User.objects.get(email=serializer.validated_data["email"])
        org = Organization.objects.get(id=id)

        # Prevent duplicate memberships
        if Membership.objects.filter(user=user_to_invite, organization=org).exists():
            return Response(
                {"detail": "User is already a member of this organization."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            membership = Membership.objects.create(
                user=user_to_invite,
                organization=org,
                role=serializer.validated_data["role"],
            )

            # Update the search vector for full-text search
            # We index full_name and email so both are searchable
            # Membership.objects.filter(pk=membership.pk).update(
            #     search_vector=SearchVector("user__full_name", "user__email")
            # )
            membership.refresh_from_db()
            membership.search_vector = SearchVector(
                Value(membership.user.full_name),
                Value(membership.user.email),
            )
            membership.save(update_fields=["search_vector"])
            AuditLog.objects.create(
                organization=org,
                actor=request.user,
                action="user_invited",
                details={
                    "invited_user": user_to_invite.email,
                    "role": serializer.validated_data["role"],
                },
            )

        return Response(
            {"detail": f"User {user_to_invite.email} added with role '{membership.role}'."},
            status=status.HTTP_201_CREATED,
        )


class ListOrgUsersView(APIView):
    """
    GET /organizations/{id}/users?limit=20&offset=0
    Admin only — paginated list of all members.
    """
    permission_classes = [IsOrgAdmin]

    def get(self, request, id):
        memberships = (
            Membership.objects
            .filter(organization_id=id)
            .select_related("user")   # JOIN — avoids N+1 queries
            .order_by("joined_at")
        )

        paginator = LimitOffsetPagination()
        paginator.default_limit = 20
        page = paginator.paginate_queryset(memberships, request)
        serializer = MemberSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class SearchOrgUsersView(APIView):
    """
    GET /organizations/{id}/users/search?q=keyword
    Admin only — PostgreSQL Full-Text Search on user names/emails.

    How FTS works:
      1. tsvector: a pre-processed list of word stems stored on each row
         Example: "John Doe" → 'doe':2 'john':1
      2. tsquery: the search term, also stemmed
         Example: "john" → 'john'
      3. @@ operator: checks if the tsquery matches the tsvector
      4. GIN index: makes this lookup O(log n) instead of O(n)

    SearchRank: orders results by relevance score
    """
    permission_classes = [IsOrgAdmin]

    def get(self, request, id):
        query = request.query_params.get("q", "").strip()
        if not query:
            return Response({"results": []})

        search_query = SearchQuery(query, search_type="plain")

        memberships = (
            Membership.objects
            .filter(organization_id=id)
            .filter(search_vector=search_query)    # FTS filter using GIN index
            .annotate(rank=SearchRank("search_vector", search_query))
            .select_related("user")
            .order_by("-rank")   # most relevant first
        )

        serializer = MemberSerializer(memberships, many=True)
        return Response({"results": serializer.data})


class CreateItemView(APIView):
    """
    POST /organizations/{id}/item
    Admin or Member — any org member can add an item.
    """
    permission_classes = [IsOrgMember]

    def post(self, request, id):
        serializer = ItemCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        org = Organization.objects.get(id=id)

        with transaction.atomic():
            item = Item.objects.create(
                organization=org,
                created_by=request.user,
                details=serializer.validated_data["item_details"],
            )

            AuditLog.objects.create(
                organization=org,
                actor=request.user,
                action="item_created",
                details={"item_id": item.id},
            )

        return Response({"item_id": item.id}, status=status.HTTP_201_CREATED)


class ListItemsView(APIView):
    """
    GET /organizations/{id}/item?limit=20&offset=0

    RBAC logic:
      - Admin → sees ALL items in the org
      - Member → sees ONLY their own items

    This is the "data isolation" requirement of multi-tenancy.
    """
    permission_classes = [IsOrgMember]

    def get(self, request, id):
        # Check if admin
        membership = Membership.objects.filter(
            user=request.user, organization_id=id
        ).first()

        items_qs = Item.objects.filter(organization_id=id).select_related("created_by")

        if membership.role == Membership.Role.MEMBER:
            items_qs = items_qs.filter(created_by=request.user)

        # Write audit log for listing
        AuditLog.objects.create(
            organization_id=id,
            actor=request.user,
            action="items_listed",
            details={"role": membership.role},
        )

        paginator = LimitOffsetPagination()
        paginator.default_limit = 20
        page = paginator.paginate_queryset(items_qs, request)
        serializer = ItemSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AuditLogListView(APIView):
    """
    GET /organizations/{id}/audit-logs
    Admin only — view all activity in the organization.
    """
    permission_classes = [IsOrgAdmin]

    def get(self, request, id):
        logs = AuditLog.objects.filter(organization_id=id).order_by("-created_at")
        paginator = LimitOffsetPagination()
        page = paginator.paginate_queryset(logs, request)
        serializer = AuditLogSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)