from django.db import models
from django.conf import settings


class Item(models.Model):
    """
    An Item belongs to an Organization and was created by a User.

    We use JSONField for 'details' because the task says:
    'item_details: { details key-value pairs }'
    meaning items can have ANY structure — we don't know the fields upfront.

    PostgreSQL stores JSONField as JSONB (binary JSON):
      - Indexed and queryable
      - Faster than plain JSON
      - Supports operators like @>, ?, etc.

    Example row:
      organization_id = 1
      created_by_id   = 3
      details         = {"title": "Laptop", "price": 999, "color": "silver"}
      created_at      = 2024-01-15 10:00:00
    """

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="items",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="items",
    )
    # Flexible schema — stores any JSON object
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "items"
        ordering = ["-created_at"]   # newest first

    def __str__(self):
        return f"Item {self.id} by {self.created_by.email}"