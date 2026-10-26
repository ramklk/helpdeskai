from rest_framework import generics, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Department, User
from .permissions import IsAdminRole, IsAgentOrAdmin
from .serializers import (CreateUserSerializer, DepartmentSerializer,
                          RegisterOrganizationSerializer, UserSerializer)


class RegisterOrganizationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        ser = RegisterOrganizationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class MeView(generics.RetrieveAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class UserViewSet(viewsets.ModelViewSet):
    """Admin-only user management, always scoped to the caller's organization."""

    permission_classes = [IsAdminRole]
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        return User.objects.filter(organization=self.request.user.organization).order_by("id")

    def get_serializer_class(self):
        return CreateUserSerializer if self.action == "create" else UserSerializer

    def perform_destroy(self, instance):
        if instance.pk == self.request.user.pk:
            raise ValidationError("You cannot delete your own account.")
        instance.delete()


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAgentOrAdmin()]
        return [IsAdminRole()]

    def get_queryset(self):
        return Department.objects.filter(organization=self.request.user.organization)

    def perform_create(self, serializer):
        serializer.save(organization=self.request.user.organization)