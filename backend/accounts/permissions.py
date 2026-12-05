from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.is_org_admin)


class IsAgentOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.is_agent_or_admin)

class HasOrganization(BasePermission):
    def has_permission(self, request, view):
        return getattr(request.user, "organization_id", None) is not None