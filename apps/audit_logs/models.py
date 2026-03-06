from django.db import models
from django.conf import settings


class AuditLog(models.Model):
    """
    Records every significant action in the system.
    This is an APPEND-ONLY table — we never update or delete rows.

    Used for two purposes:
      1. Admin oversight  → GET /organizations/{id}/audit-logs
      2. AI chatbot context → POST /organizations/{id}/audit-logs/ask

    Example row:
      organization_id = 1
      actor_id        = 5
      action          = "user_invited"
      details         = {"invited_user": "bob@test.com", "role": "member"}
      created_at      = 2024-01-15 09:30:00
    """

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,   # keep logs even if user is deleted
        null=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at"]   # newest first
        indexes = [
            # Speeds up "all logs in org X ordered by time"
            # Also speeds up chatbot's "today's logs" filter
            models.Index(
                fields=["organization", "created_at"],
                name="auditlog_org_created_idx"
            ),
        ]

    def __str__(self):
        actor_email = self.actor.email if self.actor else "deleted user"
        return f"[{self.created_at}] {actor_email} → {self.action}"