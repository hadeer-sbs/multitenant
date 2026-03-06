import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from apps.authentication.models import User
from apps.organizations.models import Organization, Membership
from apps.items.models import Item
from apps.audit_logs.models import AuditLog


# ─── Helpers ──────────────────────────────────────────────────────────────────

def create_user(email, password="TestPass123", full_name="Test User"):
    return User.objects.create_user(
        email=email,
        password=password,
        full_name=full_name,
    )


def get_auth_client(user):
    client = APIClient()
    token = str(RefreshToken.for_user(user).access_token)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


def create_org_with_admin(admin_user, org_name="Test Org"):
    org = Organization.objects.create(
        name=org_name,
        created_by=admin_user,
    )
    Membership.objects.create(
        user=admin_user,
        organization=org,
        role=Membership.Role.ADMIN,
    )
    return org


def add_member_to_org(user, org):
    return Membership.objects.create(
        user=user,
        organization=org,
        role=Membership.Role.MEMBER,
    )


# ─── Test 1: Authentication ───────────────────────────────────────────────────

@pytest.mark.django_db
class TestAuthentication:

    def test_register_success(self):
        client = APIClient()
        response = client.post("/auth/register", {
            "email": "newuser@test.com",
            "password": "SecurePass123",
            "full_name": "New User",
        }, format="json")
        assert response.status_code == 201
        assert "access_token" in response.data
        assert User.objects.filter(email="newuser@test.com").exists()

    def test_register_duplicate_email_fails(self):
        create_user("existing@test.com")
        client = APIClient()
        response = client.post("/auth/register", {
            "email": "existing@test.com",
            "password": "Pass1234",
            "full_name": "Duplicate",
        }, format="json")
        assert response.status_code == 400

    def test_register_weak_password_fails(self):
        client = APIClient()
        response = client.post("/auth/register", {
            "email": "user@test.com",
            "password": "123",
            "full_name": "User",
        }, format="json")
        assert response.status_code == 400

    def test_login_success(self):
        create_user("login@test.com", password="LoginPass123")
        client = APIClient()
        response = client.post("/auth/login", {
            "email": "login@test.com",
            "password": "LoginPass123",
        }, format="json")
        assert response.status_code == 200
        assert "access_token" in response.data

    def test_login_wrong_password_fails(self):
        create_user("user@test.com", password="CorrectPass123")
        client = APIClient()
        response = client.post("/auth/login", {
            "email": "user@test.com",
            "password": "WrongPassword",
        }, format="json")
        assert response.status_code == 401

    def test_login_nonexistent_user_fails(self):
        client = APIClient()
        response = client.post("/auth/login", {
            "email": "nobody@test.com",
            "password": "SomePass123",
        }, format="json")
        assert response.status_code == 401

    def test_protected_endpoint_without_token_fails(self):
        client = APIClient()
        response = client.get("/organizations/1/users")
        assert response.status_code == 401

    def test_invalid_token_fails(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer fake.token.here")
        response = client.get("/organizations/1/users")
        assert response.status_code == 401


# ─── Test 2: Organizations ────────────────────────────────────────────────────

@pytest.mark.django_db
class TestOrganizations:

    def test_create_organization_success(self):
        admin = create_user("admin@test.com")
        client = get_auth_client(admin)
        response = client.post("/organizations/", {
            "org_name": "My Company",
        }, format="json")
        assert response.status_code == 201
        assert "org_id" in response.data
        assert Organization.objects.filter(name="My Company").exists()

    def test_create_org_auto_assigns_admin_role(self):
        admin = create_user("admin@test.com")
        client = get_auth_client(admin)
        response = client.post("/organizations/", {
            "org_name": "My Company",
        }, format="json")
        org_id = response.data["org_id"]
        membership = Membership.objects.get(user=admin, organization_id=org_id)
        assert membership.role == Membership.Role.ADMIN

    def test_create_org_creates_audit_log(self):
        admin = create_user("admin@test.com")
        client = get_auth_client(admin)
        response = client.post("/organizations/", {
            "org_name": "My Company",
        }, format="json")
        org_id = response.data["org_id"]
        assert AuditLog.objects.filter(
            organization_id=org_id,
            action="organization_created",
        ).exists()

    def test_create_org_requires_auth(self):
        client = APIClient()
        response = client.post("/organizations/", {
            "org_name": "My Company",
        }, format="json")
        assert response.status_code == 401

    def test_invite_user_success(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        client = get_auth_client(admin)
        response = client.post(f"/organizations/{org.id}/user", {
            "email": "member@test.com",
            "role": "member",
        }, format="json")
        assert response.status_code == 201
        assert Membership.objects.filter(
            user=member,
            organization=org,
        ).exists()

    def test_invite_nonexistent_user_fails(self):
        admin = create_user("admin@test.com")
        org = create_org_with_admin(admin)
        client = get_auth_client(admin)
        response = client.post(f"/organizations/{org.id}/user", {
            "email": "ghost@test.com",
            "role": "member",
        }, format="json")
        assert response.status_code == 400

    def test_member_cannot_invite_users(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        create_user("other@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        client = get_auth_client(member)
        response = client.post(f"/organizations/{org.id}/user", {
            "email": "other@test.com",
            "role": "member",
        }, format="json")
        assert response.status_code == 403

    def test_list_users_admin_success(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        client = get_auth_client(admin)
        response = client.get(f"/organizations/{org.id}/users")
        assert response.status_code == 200
        assert response.data["count"] == 2

    def test_list_users_member_forbidden(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        client = get_auth_client(member)
        response = client.get(f"/organizations/{org.id}/users")
        assert response.status_code == 403

    def test_outsider_cannot_access_org(self):
        admin = create_user("admin@test.com")
        outsider = create_user("outsider@test.com")
        org = create_org_with_admin(admin)
        client = get_auth_client(outsider)
        response = client.get(f"/organizations/{org.id}/users")
        assert response.status_code == 403

    def test_invite_same_user_twice_fails(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        client = get_auth_client(admin)
        response = client.post(f"/organizations/{org.id}/user", {
            "email": "member@test.com",
            "role": "member",
        }, format="json")
        assert response.status_code == 400


# ─── Test 3: Items ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestItems:

    def test_create_item_success(self):
        admin = create_user("admin@test.com")
        org = create_org_with_admin(admin)
        client = get_auth_client(admin)
        response = client.post(f"/organizations/{org.id}/item", {
            "item_details": {"title": "Laptop", "price": 999}
        }, format="json")
        assert response.status_code == 201
        assert "item_id" in response.data

    def test_member_can_create_item(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        client = get_auth_client(member)
        response = client.post(f"/organizations/{org.id}/item", {
            "item_details": {"title": "Phone"}
        }, format="json")
        assert response.status_code == 201

    def test_outsider_cannot_create_item(self):
        admin = create_user("admin@test.com")
        outsider = create_user("outsider@test.com")
        org = create_org_with_admin(admin)
        client = get_auth_client(outsider)
        response = client.post(f"/organizations/{org.id}/item", {
            "item_details": {"title": "Stolen"}
        }, format="json")
        assert response.status_code == 403

    def test_admin_sees_all_items(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        Item.objects.create(organization=org, created_by=admin, details={"title": "Admin item"})
        Item.objects.create(organization=org, created_by=member, details={"title": "Member item"})
        client = get_auth_client(admin)
        response = client.get(f"/organizations/{org.id}/items")
        assert response.status_code == 200
        assert response.data["count"] == 2

    def test_member_sees_only_own_items(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        Item.objects.create(organization=org, created_by=admin, details={"title": "Admin item"})
        Item.objects.create(organization=org, created_by=member, details={"title": "Member item"})
        client = get_auth_client(member)
        response = client.get(f"/organizations/{org.id}/items")
        assert response.status_code == 200
        assert response.data["count"] == 1
        assert response.data["results"][0]["details"]["title"] == "Member item"

    def test_items_are_org_isolated(self):
        admin1 = create_user("admin1@test.com")
        admin2 = create_user("admin2@test.com")
        org1 = create_org_with_admin(admin1, org_name="Org 1")
        org2 = create_org_with_admin(admin2, org_name="Org 2")
        Item.objects.create(organization=org1, created_by=admin1, details={"title": "Org1 item"})
        client = get_auth_client(admin2)
        response = client.get(f"/organizations/{org2.id}/items")
        assert response.status_code == 200
        assert response.data["count"] == 0


# ─── Test 4: Audit Logs ───────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAuditLogs:

    def test_admin_can_view_audit_logs(self):
        admin = create_user("admin@test.com")
        org = create_org_with_admin(admin)
        AuditLog.objects.create(
            organization=org, actor=admin,
            action="test_action", details={},
        )
        client = get_auth_client(admin)
        response = client.get(f"/organizations/{org.id}/audit-logs")
        assert response.status_code == 200
        assert response.data["count"] >= 1

    def test_member_cannot_view_audit_logs(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        client = get_auth_client(member)
        response = client.get(f"/organizations/{org.id}/audit-logs")
        assert response.status_code == 403

    def test_audit_log_created_on_item_creation(self):
        admin = create_user("admin@test.com")
        org = create_org_with_admin(admin)
        client = get_auth_client(admin)
        client.post(f"/organizations/{org.id}/item", {
            "item_details": {"title": "Test"}
        }, format="json")
        assert AuditLog.objects.filter(
            organization=org, action="item_created",
        ).exists()

    def test_audit_log_created_on_user_invite(self):
        admin = create_user("admin@test.com")
        create_user("member@test.com")
        org = create_org_with_admin(admin)
        client = get_auth_client(admin)
        client.post(f"/organizations/{org.id}/user", {
            "email": "member@test.com",
            "role": "member",
        }, format="json")
        assert AuditLog.objects.filter(
            organization=org, action="user_invited",
        ).exists()


# ─── Test 5: RBAC Summary ─────────────────────────────────────────────────────

@pytest.mark.django_db
class TestRBAC:

    def test_unauthenticated_blocked_everywhere(self):
        client = APIClient()
        endpoints = [
            ("GET",  "/organizations/1/users"),
            ("GET",  "/organizations/1/items"),
            ("GET",  "/organizations/1/audit-logs"),
            ("POST", "/organizations/"),
        ]
        for method, url in endpoints:
            response = client.get(url) if method == "GET" else client.post(url, {}, format="json")
            assert response.status_code == 401, f"Expected 401 for {method} {url}"

    def test_admin_can_access_all_org_endpoints(self):
        admin = create_user("admin@test.com")
        org = create_org_with_admin(admin)
        client = get_auth_client(admin)
        assert client.get(f"/organizations/{org.id}/users").status_code == 200
        assert client.get(f"/organizations/{org.id}/items").status_code == 200
        assert client.get(f"/organizations/{org.id}/audit-logs").status_code == 200

    def test_member_blocked_from_admin_endpoints(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        client = get_auth_client(member)
        assert client.get(f"/organizations/{org.id}/users").status_code == 403
        assert client.get(f"/organizations/{org.id}/audit-logs").status_code == 403

    def test_member_can_access_item_endpoints(self):
        admin = create_user("admin@test.com")
        member = create_user("member@test.com")
        org = create_org_with_admin(admin)
        add_member_to_org(member, org)
        client = get_auth_client(member)
        assert client.get(f"/organizations/{org.id}/items").status_code == 200