from django.db.models import Q

from .models import Document


def visible_documents(user):
    if not user.is_authenticated or user.organization_id is None:
        return Document.objects.none()

    visible = Q(access_level=Document.Access.PUBLIC)

    if user.department_id is not None:
        visible |= Q(
            access_level=Document.Access.DEPARTMENT,
            department_id=user.department_id,
            department__organization_id=user.organization_id,
        )

    if user.is_agent_or_admin:
        visible |= Q(access_level=Document.Access.RESTRICTED)

    return Document.objects.filter(
        visible,
        organization_id=user.organization_id,
    )