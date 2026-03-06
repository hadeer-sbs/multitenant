"""
Authentication Views

POST /auth/register  → create a new account
POST /auth/login     → validate credentials and return JWT tokens
POST /auth/refresh   → get a new access token using refresh token
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.tokens import RefreshToken

from apps.authentication.serializers import RegisterSerializer, LoginSerializer


def get_tokens_for_user(user):
    """
    Generate JWT access + refresh tokens for a user.

    RefreshToken.for_user() creates a signed JWT containing:
      {
        "user_id": 1,    ← who this token belongs to
        "exp": ...,      ← expiry timestamp
        "iat": ...,      ← issued at timestamp
      }

    Access token  → short lived (24h) sent with every API request
    Refresh token → long lived (7d) used only to get new access tokens
    """
    refresh = RefreshToken.for_user(user)
    return {
        "access_token": str(refresh.access_token),
        "refresh_token": str(refresh),
        "token_type": "bearer",
    }


class RegisterView(APIView):
    """
    POST /auth/register

    AllowAny = no JWT required, this is a public endpoint.
    Anyone can create an account.

    Request body:
    {
        "email": "user@example.com",
        "password": "StrongPassword123",
        "full_name": "John Doe"
    }

    Response:
    {
        "message": "Account created successfully.",
        "access_token": "eyJ...",
        "refresh_token": "eyJ...",
        "token_type": "bearer"
    }
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            tokens = get_tokens_for_user(user)
            return Response(
                {
                    "message": "Account created successfully.",
                    **tokens
                },
                status=status.HTTP_201_CREATED
            )
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )


class LoginView(APIView):
    """
    POST /auth/login

    Validates credentials and returns JWT tokens.
    AllowAny = no JWT required, this is a public endpoint.

    Request body:
    {
        "email": "user@example.com",
        "password": "StrongPassword123"
    }

    Response:
    {
        "access_token": "eyJ...",
        "refresh_token": "eyJ...",
        "token_type": "bearer"
    }
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={"request": request}
        )
        if serializer.is_valid():
            user = serializer.validated_data["user"]
            tokens = get_tokens_for_user(user)
            return Response(tokens, status=status.HTTP_200_OK)
        return Response(
            serializer.errors,
            status=status.HTTP_401_UNAUTHORIZED
        )