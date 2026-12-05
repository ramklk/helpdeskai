from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Department, Organization, User
from django.db import transaction

class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name"]


class UserSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "role",
                  "organization", "organization_name", "department", "department_name"]
        read_only_fields = fields


class RegisterOrganizationSerializer(serializers.Serializer):
    """Creates a new tenant and its first admin user in one call."""

    organization_name = serializers.CharField(max_length=200)
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate_organization_name(self, value):
        if Organization.objects.filter(name__iexact=value).exists():
            raise serializers.ValidationError("An organization with this name already exists.")
        return value

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is taken.")
        return value

    def validate(self, attrs):
        validate_password(attrs["password"])
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        organization = Organization.objects.create(
            name=validated_data["organization_name"]
        )
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
            organization=organization,    
            role=User.Role.ADMIN,
        )


class CreateUserSerializer(serializers.ModelSerializer):
    """An admin creates employees/agents inside their own organization."""

    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "password", "role", "department"]

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate_department(self, dept):
        org = self.context["request"].user.organization
        if dept and dept.organization_id != org.id:
            raise serializers.ValidationError("Department belongs to another organization.")
        return dept

    def create(self, data):
        password = data.pop("password")
        return User.objects.create_user(
            password=password, organization=self.context["request"].user.organization, **data
        )