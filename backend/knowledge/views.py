from django.shortcuts import render

# Create your views here.
from pathlib import Path

from django.http import FileResponse
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import BasePermission, IsAuthenticated

from accounts.permissions import IsAdminRole

from .queries import visible_documents
from .serializers import DocumentSerializer
from rest_framework.permissions import IsAuthenticated
from accounts.permissions import HasOrganization, IsAdminRole




class DocumentViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = DocumentSerializer
    permission_classes = [IsAuthenticated, HasOrganization]
    parser_classes = [MultiPartParser, FormParser]

    def get_permissions(self):
        permissions = super().get_permissions()
        if self.action == "create":
            permissions.append(IsAdminRole())
        return permissions

    def get_queryset(self):
        return visible_documents(self.request.user).order_by("-created_at", "-id")

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(organization=user.organization, uploaded_by=user)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        document = self.get_object()
        try:
            source = document.file.open("rb")
        except FileNotFoundError as exc:
            raise NotFound("Document file not found.") from exc

        response = FileResponse(
            source,
            as_attachment=True,
            filename=Path(document.file.name).name,
            content_type="application/octet-stream",
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response