import pytest
from unittest.mock import patch, AsyncMock
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from apps.authentication.models import User
from apps.organizations.models import Organization, Membership
from apps.audit_logs.models import AuditLog
from django.conf import settings
from datetime import date
import os

def create_user(email, password="TestPass123", full_name="Test User"):
    return User.objects.create_user(email=email, password=password, full_name=full_name)

def get_auth_client(user):
    token = str(RefreshToken.for_user(user).access_token)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client

def create_org_with_admin(admin_user, org_name="Test Org"):
    org = Organization.objects.create(name=org_name, created_by=admin_user)
    Membership.objects.create(user=admin_user, organization=org, role=Membership.Role.ADMIN)
    return org

def add_member_to_org(user, org):
    return Membership.objects.create(user=user, organization=org, role=Membership.Role.MEMBER)


@pytest.mark.django_db
class TestChatbot:

    @pytest.fixture
    def admin_user(self):
        return create_user("admin@test.com")

    @pytest.fixture
    def member_user(self):
        return create_user("member@test.com")

    @pytest.fixture
    def outsider_user(self):
        return create_user("outsider@test.com")

    @pytest.fixture
    def organization(self, admin_user):
        return create_org_with_admin(admin_user)

    @pytest.fixture
    def admin_client(self, admin_user):
        return get_auth_client(admin_user)

    @pytest.fixture
    def member_client(self, member_user, organization):
        add_member_to_org(member_user, organization)
        return get_auth_client(member_user)

    @pytest.fixture
    def outsider_client(self, outsider_user):
        return get_auth_client(outsider_user)

    @pytest.fixture(autouse=True)
    def setup_ai_provider(self):
        os.environ.setdefault("OPENAI_API_KEY", "test-openai-key")
        os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
        original = getattr(settings, "AI_PROVIDER", "gemini")
        settings.AI_PROVIDER = "openai"
        yield
        settings.AI_PROVIDER = original

    def test_admin_can_access_chatbot(self, admin_client, organization):
        with patch("apps.chatbot.views.call_openai", return_value="Mocked response."):
            response = admin_client.post(
                f"/organizations/{organization.id}/audit-logs/ask",
                {"question": "How many users today?"},
                format="json",
            )
        assert response.status_code == 200

    def test_member_cannot_access_chatbot(self, member_client, organization):
        response = member_client.post(
            f"/organizations/{organization.id}/audit-logs/ask",
            {"question": "How many users today?"},
            format="json",
        )
        assert response.status_code == 403

    def test_outsider_cannot_access_chatbot(self, outsider_client, organization):
        response = outsider_client.post(
            f"/organizations/{organization.id}/audit-logs/ask",
            {"question": "How many users today?"},
            format="json",
        )
        assert response.status_code == 403

    def test_unauthenticated_cannot_access_chatbot(self, organization):
        response = APIClient().post(
            f"/organizations/{organization.id}/audit-logs/ask",
            {"question": "How many users today?"},
            format="json",
        )
        assert response.status_code == 401

    @patch("apps.chatbot.views.call_openai", return_value="Mocked OpenAI response.")
    def test_chatbot_uses_openai_service_non_streaming(self, mock_call, admin_client, organization, admin_user):
        AuditLog.objects.create(
            organization=organization,
            actor=admin_user,
            action="user_login",
            details={"email": admin_user.email},
            created_at=date.today(),
        )
        response = admin_client.post(
            f"/organizations/{organization.id}/audit-logs/ask",
            {"question": "Summarize today's activity."},
            format="json",
        )
        assert response.status_code == 200
        assert response.data["answer"] == "Mocked OpenAI response."

    @patch("apps.chatbot.views.stream_openai")
    def test_chatbot_uses_openai_service_streaming(self, mock_stream, admin_client, organization):
        mock_stream.return_value = iter([
            'data: {"token": "Mocked "}\n\n',
            'data: {"token": "streaming "}\n\n',
            'data: {"token": "response."}\n\n',
            "data: [DONE]\n\n",
        ])
        response = admin_client.post(
            f"/organizations/{organization.id}/audit-logs/ask",
            {"question": "Tell me a story.", "stream": True},
            format="json",
        )
        assert response.status_code == 200
        content = b"".join(response.streaming_content).decode("utf-8")
        assert 'data: {"token": "Mocked "}' in content
        assert "data: [DONE]" in content

    @patch("apps.chatbot.views.call_openai", return_value="No activity found.")
    def test_chatbot_handles_no_logs_gracefully(self, mock_call, admin_client, organization):
        response = admin_client.post(
            f"/organizations/{organization.id}/audit-logs/ask",
            {"question": "What happened today?"},
            format="json",
        )
        assert response.status_code == 200
        assert response.data["answer"] == "No activity found."

    @patch("apps.chatbot.views.call_gemini", return_value="Mocked Gemini response.")
    def test_chatbot_uses_gemini_when_configured(self, mock_call, admin_client, organization):
        settings.AI_PROVIDER = "gemini"
        response = admin_client.post(
            f"/organizations/{organization.id}/audit-logs/ask",
            {"question": "Gemini question?"},
            format="json",
        )
        assert response.status_code == 200
        assert response.data["answer"] == "Mocked Gemini response."

    @patch("apps.chatbot.views.stream_gemini")
    def test_chatbot_uses_gemini_streaming_when_configured(self, mock_stream, admin_client, organization):
        settings.AI_PROVIDER = "gemini"
        mock_stream.return_value = iter([
            'data: {"token": "Gemini stream"}\n\n',
            "data: [DONE]\n\n",
        ])
        response = admin_client.post(
            f"/organizations/{organization.id}/audit-logs/ask",
            {"question": "Gemini stream question?", "stream": True},
            format="json",
        )
        assert response.status_code == 200
        content = b"".join(response.streaming_content).decode("utf-8")
        assert 'data: {"token": "Gemini stream"}' in content