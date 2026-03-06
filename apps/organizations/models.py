
from django.db import models
from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField


class Organization(models.Model):
    """
    Represents a tenant (company/team).
    Each organization is isolated — users only see their own org's data.
    """
    name = models.CharField(max_length=255)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,   # if creator is deleted, org still exists
        null=True,
        related_name="created_organizations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "organizations"

    def __str__(self):
        return self.name


class Membership(models.Model):
   
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        MEMBER = "member", "Member"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.MEMBER,
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    # ── Full-Text Search Support ────────────────────────────────────────────
    # search_vector stores a pre-computed tsvector for fast FTS queries.
    # We'll populate this via a trigger or signal.
    # GinIndex makes searching this vector very fast (inverted index).
    search_vector = SearchVectorField(null=True, blank=True)

    class Meta:
        db_table = "memberships"
        unique_together = [("user", "organization")]
        indexes = [
            GinIndex(fields=["search_vector"], name="membership_search_idx"),
        ]

    def __str__(self):
        return f"{self.user.email} @ {self.organization.name} ({self.role})"