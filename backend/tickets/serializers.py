from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers

from accounts.models import Department, User

from .models import Ticket, TicketComment


class TicketSerializer(serializers.ModelSerializer):
    description = serializers.CharField(max_length=10_000)

    class Meta:
        model = Ticket
        fields = (
            "id", "title", "description", "status", "priority", "department",
            "created_by", "assigned_to", "ai_category", "ai_confidence",
            "created_at", "updated_at", "resolved_at",
        )
        read_only_fields = (
            "status", "priority", "department", "created_by", "assigned_to",
            "ai_category", "ai_confidence", "created_at", "updated_at",
            "resolved_at",
        )


class TicketUpdateSerializer(serializers.ModelSerializer):
    department = serializers.IntegerField(
        source="department_id", min_value=1, required=False, allow_null=True
    )
    assigned_to = serializers.IntegerField(
        source="assigned_to_id", min_value=1, required=False, allow_null=True
    )

    class Meta:
        model = Ticket
        fields = ("status", "priority", "department", "assigned_to")

    def validate_department(self, department_id):
        if department_id is not None:
            user = self.context["request"].user
            get_object_or_404(
                Department, pk=department_id, organization_id=user.organization_id
            )
        return department_id

    def validate_assigned_to(self, assignee_id):
        if assignee_id is not None:
            user = self.context["request"].user
            assignee = get_object_or_404(
                User, pk=assignee_id, organization_id=user.organization_id
            )
            if not assignee.is_active or not assignee.is_agent_or_admin:
                raise serializers.ValidationError("Choose an active agent or admin.")
        return assignee_id

    def validate_status(self, new_status):
        current = self.instance.status
        transitions = {
            Ticket.Status.OPEN: {Ticket.Status.IN_PROGRESS},
            Ticket.Status.IN_PROGRESS: {Ticket.Status.RESOLVED},
            Ticket.Status.RESOLVED: {
                Ticket.Status.IN_PROGRESS,
                Ticket.Status.CLOSED,
            },
            Ticket.Status.CLOSED: set(),
        }
        if new_status != current and new_status not in transitions[current]:
            raise serializers.ValidationError(
                f"Cannot move from {current} to {new_status}."
            )
        return new_status

    def update(self, ticket, validated_data):
        new_status = validated_data.get("status", ticket.status)
        if new_status != ticket.status:
            if new_status == Ticket.Status.RESOLVED:
                validated_data["resolved_at"] = timezone.now()
            elif new_status == Ticket.Status.IN_PROGRESS:
                validated_data["resolved_at"] = None
        return super().update(ticket, validated_data)


class TicketCommentSerializer(serializers.ModelSerializer):
    body = serializers.CharField(max_length=10_000)

    class Meta:
        model = TicketComment
        fields = ("id", "author", "body", "is_internal", "ai_suggested", "created_at")
        read_only_fields = ("author", "ai_suggested", "created_at")