from rest_framework import serializers
from apps.organizations.models import Organization, Membership
from apps.authentication.models import User


class OrganizationCreateSerializer(serializers.Serializer):
    

    org_name = serializers.CharField(
        max_length=255,
        help_text="Name of the organization to create"
    )


class InviteUserSerializer(serializers.Serializer):

    email = serializers.EmailField(
        help_text="Email of the existing user to invite"
    )
    role = serializers.ChoiceField(
        choices=Membership.Role.choices,
        help_text="Role to assign: 'admin' or 'member'"
    )

    def validate_email(self, value):
        """
        We check the user exists BEFORE trying to create the membership,
        so we return a clear error message instead of a database exception.
        """
        if not User.objects.filter(email=value).exists():
            raise serializers.ValidationError(
                "No user found with this email address. "
                "The user must register first before being invited."
            )
        return value


class MemberSerializer(serializers.ModelSerializer):

    user_id = serializers.IntegerField(
        source="user.id",
        read_only=True
    )
    email = serializers.EmailField(
        source="user.email",
        read_only=True
    )
    full_name = serializers.CharField(
        source="user.full_name",
        read_only=True
    )

    class Meta:
        model = Membership
        fields = [
            "user_id",
            "email",
            "full_name",
            "role",
            "joined_at",
        ]


class OrganizationSerializer(serializers.ModelSerializer):

    created_by_email = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "created_by_email",
            "created_at",
        ]

    def get_created_by_email(self, obj):
        """
        Returns the email of the user who created this organization.
        Returns 'deleted user' if that user no longer exists.
        """
        if obj.created_by:
            return obj.created_by.email
        return "deleted user"