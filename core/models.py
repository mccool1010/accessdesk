from django.db import models
from django.db.models.functions import Lower
from django.core.exceptions import ValidationError
from django.conf import settings
import hashlib


class Organization(models.Model):
    name = models.CharField(max_length=200, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="unique_organization_name_any_case",
                violation_error_message="An organization with this name already exists.",
            ),
        ]

    def __str__(self):
        return self.name


class Employee(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    email = models.EmailField()
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                "organization", Lower("email"),
                name="unique_email_per_organization",
            ),
        ]

    def __str__(self):
        return self.name


class ConnectedApp(models.Model):
    class Provider(models.TextChoices):
        GITHUB = "github", "GitHub"
        GOOGLE = "google", "Google Workspace"

    organization = models.ForeignKey(Organization, on_delete=models.PROTECT)
    owner = models.ForeignKey(Employee, on_delete=models.PROTECT, null=True, blank=True)
    name = models.CharField(max_length=200)
    provider = models.CharField(max_length=20, choices=Provider.choices)
    installation_id = models.PositiveBigIntegerField(null=True, blank=True)
    external_id = models.CharField(max_length=255, blank=True)
    connected_at = models.DateTimeField(auto_now_add=True)
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"],
                condition=models.Q(provider="github"),
                name="unique_github_app_per_organization",
            ),
            models.UniqueConstraint(
                fields=["organization", "owner", "external_id"],
                condition=models.Q(provider="google"),
                name="unique_google_grant_per_person",
            ),
        ]

    def clean(self):
        if self.organization_id and self.owner_id:
            if self.owner.organization_id != self.organization_id:
                raise ValidationError("The owner must belong to the same organization as the app.")

    def __str__(self):
        return self.name


class AccessGrant(models.Model):
    app = models.ForeignKey(ConnectedApp, on_delete=models.CASCADE)
    scope = models.CharField(max_length=255)
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["app", "scope"],
                name="unique_scope_per_app",
            ),
        ]

    def __str__(self):
        return self.scope


class Membership(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        VIEWER = "viewer", "Viewer"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VIEWER)

    def __str__(self):
        return f"{self.user} - {self.organization}"


class AuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    actor_name = models.CharField(max_length=150)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, null=True)
    action = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    prev_hash = models.CharField(max_length=64, blank=True)
    hash = models.CharField(max_length=64, blank=True)

    def compute_hash(self):
        text = "|".join([
            self.prev_hash,
            self.actor_name,
            str(self.organization_id),
            self.action,
            self.created_at.isoformat(),
        ])
        return hashlib.sha256(text.encode()).hexdigest()

    def __str__(self):
        return f"{self.actor_name}: {self.action}"


class AuditChainHead(models.Model):
    last_hash = models.CharField(max_length=64, blank=True)

    def __str__(self):
        return self.last_hash or "(empty log)"
