"""
Authentication Serializers

Serializers do two things:
  1. VALIDATION  - check incoming request data
  2. SERIALIZATION - convert Python objects to JSON

RegisterSerializer → validates register request data and creates user
LoginSerializer    → validates login credentials
"""
from rest_framework import serializers
from django.contrib.auth import authenticate
from apps.authentication.models import User


class RegisterSerializer(serializers.ModelSerializer):
    """
    Validates and handles POST /auth/register

    password is write_only so it NEVER appears in any response.
    We use create_user() so the password gets properly HASHED.
    NEVER store plain text passwords.
    """
    password = serializers.CharField(
        write_only=True,
        min_length=8,
        style={"input_type": "password"}
    )

    class Meta:
        model = User
        fields = ["email", "password", "full_name"]

    def create(self, validated_data):
        """
        Called by serializer.save()
        create_user() hashes the password automatically using PBKDF2.
        """
        user = User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"],
        )
        return user


class LoginSerializer(serializers.Serializer):
    """
    Validates and handles POST /auth/login

    We use plain Serializer (not ModelSerializer) because
    we are not creating or reading a model row —
    we are just validating credentials and returning tokens.

    Django's authenticate() checks email + password against the DB.
    Returns None if credentials are wrong.
    """
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, data):
        """
        validate() is called automatically by serializer.is_valid()
        This is where we check if the credentials are correct.
        """
        user = authenticate(
            request=self.context.get("request"),
            username=data["email"],     # Django uses 'username' key internally
            password=data["password"],
        )
        if not user:
            raise serializers.ValidationError(
                "Invalid email or password."
            )
        if not user.is_active:
            raise serializers.ValidationError(
                "This account has been disabled."
            )

        data["user"] = user
        return data