from django.contrib.auth.models import AbstractUser
from django.db import models


class Organization(models.Model):
    """A tenant (company). All data belongs to exactly one organization."""
    name = models.CharField(max_length=200, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Department(models.Model):
    """Used for document access and ticket routing (IT, HR, Finance...)."""
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="departments")
    name = models.CharField(max_length=100)

    class Meta:
        unique_together = ("organization", "name")

    def __str__(self):
        return f"{self.organization.name} / {self.name}"


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        AGENT = "agent", "Support agent"
        EMPLOYEE = "employee", "Employee"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="users", null=True, blank=True
    )
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, related_name="members", null=True, blank=True
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.EMPLOYEE)

    @property
    def is_org_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def is_agent_or_admin(self):
        return self.role in (self.Role.ADMIN, self.Role.AGENT)