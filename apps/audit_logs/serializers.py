from rest_framework import serializers
from apps.audit_logs.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    """
    Serializes an AuditLog entry for:
    GET /organizations/{id}/audit-logs

    actor_email is pulled from the related User model.
    Returns 'deleted user' if the actor was removed from the system.
    """

    actor_email = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor_email",
            "action",
            "details",
            "created_at",
        ]

    def get_actor_email(self, obj):
        """
        SerializerMethodField automatically calls get_<field_name>().
        We check if actor exists because it can be NULL
        (actor is SET_NULL when user is deleted).
        """
        if obj.actor:
            return obj.actor.email
        return "deleted user"