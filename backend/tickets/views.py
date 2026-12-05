from django.db import transaction
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.permissions import HasOrganization, IsAgentOrAdmin

from .models import Ticket
from .serializers import (
    TicketCommentSerializer,
    TicketSerializer,
    TicketUpdateSerializer,
)


class TicketViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = TicketSerializer
    permission_classes = [IsAuthenticated, HasOrganization]

    def get_serializer_class(self):
        if self.action == "partial_update":
            return TicketUpdateSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        user = self.request.user
        tickets = Ticket.objects.filter(organization_id=user.organization_id)
        if not user.is_agent_or_admin:
            tickets = tickets.filter(created_by_id=user.pk)
        return tickets.order_by("-created_at", "-id")

    def perform_create(self, serializer):
        user = self.request.user
        department = user.department
        if department is not None and department.organization_id != user.organization_id:
            department = None

        serializer.save(
            organization_id=user.organization_id,
            created_by=user,
            department=department,
        )

    @transaction.atomic
    def partial_update(self, request, pk=None):
        can_update = IsAgentOrAdmin().has_permission(request, self)
        tickets = self.get_queryset()
        if can_update:
            tickets = tickets.select_for_update()

        ticket = get_object_or_404(tickets, pk=pk)
        self.check_object_permissions(request, ticket)

        if not can_update:
            raise PermissionDenied("Only agents and admins can update ticket workflow.")

        update = self.get_serializer(ticket, data=request.data, partial=True)
        update.is_valid(raise_exception=True)
        ticket = update.save()
        return Response(TicketSerializer(ticket).data)

    @action(detail=True, methods=["get", "post"], serializer_class=TicketCommentSerializer)
    def comments(self, request, pk=None):
        ticket = self.get_object()
        user = request.user
        can_see_internal = user.is_agent_or_admin and user.pk != ticket.created_by_id

        if request.method == "POST":
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            if serializer.validated_data.get("is_internal", False) and not can_see_internal:
                raise PermissionDenied(
                    "Only support staff other than the ticket creator can post internal notes."
                )
            serializer.save(ticket=ticket, author=user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        comments = ticket.comments.order_by("created_at", "id")
        if not can_see_internal:
            comments = comments.filter(is_internal=False)

        page = self.paginate_queryset(comments)
        if page is not None:
            data = self.get_serializer(page, many=True).data
            return self.get_paginated_response(data)
        return Response(self.get_serializer(comments, many=True).data)