import logging
from pathlib import Path

from django.db import DatabaseError
from rest_framework import serializers
from rest_framework.exceptions import NotFound

from accounts.models import Department

from .models import Document

logger = logging.getLogger(__name__)


class DepartmentField(serializers.PrimaryKeyRelatedField):
    def get_queryset(self):
        user = self.context["request"].user
        return super().get_queryset().filter(
            organization_id=user.organization_id
        )

    def to_internal_value(self, data):
        try:
            return super().to_internal_value(data)
        except serializers.ValidationError as exc:
            if exc.get_codes() == ["does_not_exist"]:
                raise NotFound("Department not found.") from exc
            raise


class DocumentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)
    access_level = serializers.ChoiceField(
        choices=Document.Access.choices,
        default=Document.Access.RESTRICTED,
    )
    department = DepartmentField(
        queryset=Department.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Document
        fields = (
            "id", "title", "file", "access_level",
            "department", "status", "created_at",
        )
        read_only_fields = ("status", "created_at")

    def create(self, validated_data):
        document = Document(**validated_data)
        try:
            document.save()
        except DatabaseError:
            # FileField can save the bytes before the database insert fails.
            if document.file._committed:
                try:
                    document.file.delete(save=False)
                except OSError:
                    logger.exception("Could not remove the orphaned document upload.")
            raise
        return document

    def validate_file(self, upload):
        if upload.size > 25 * 1024 * 1024:
            raise serializers.ValidationError("Maximum file size is 25 MB.")

        suffix = Path(upload.name).suffix.lower()
        if suffix not in {".pdf", ".docx", ".txt", ".md"}:
            raise serializers.ValidationError(
                "Upload a PDF, DOCX, TXT, or MD file."
            )

        header = upload.read(5)
        upload.seek(0)

        if suffix == ".pdf" and header != b"%PDF-":
            raise serializers.ValidationError("The file has an invalid PDF header.")
        if suffix == ".docx" and not header.startswith(b"PK\x03\x04"):
            raise serializers.ValidationError("The file has an invalid DOCX header.")

        return upload

    def validate(self, attrs):
        needs_department = attrs["access_level"] == Document.Access.DEPARTMENT
        has_department = attrs.get("department") is not None

        if needs_department != has_department:
            raise serializers.ValidationError({
                "department": "Supply a department only for department-level documents."
            })

        return attrs