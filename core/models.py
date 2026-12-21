from django.db import models
from django.db.models.functions import Lower



class Organization (models.Model):
    name  = models.CharField(max_length=200, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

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