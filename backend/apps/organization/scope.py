"""Which part of the structure a user works with.

A cabinet is a :class:`Direction`. People without district-wide rights only reach the rows of
their own cabinet; the filters below are applied to the database query itself, so nothing
from another cabinet is ever loaded.
"""

from django.db.models import Q, QuerySet

from apps.core.exceptions import WorkflowForbidden
from apps.core.permissions import Perm, has_permission

from .models import Direction, Mahalla, Organization, TelegramGroup

DISTRICT_PERMISSIONS = (
    Perm.VIEW_ALL_TASKS,
    Perm.VIEW_USERS,
    Perm.MANAGE_USERS,
    Perm.MANAGE_DELEGATIONS,
    Perm.MANAGE_DIRECTIONS,
    Perm.MANAGE_MAHALLAS,
    Perm.MANAGE_GROUPS,
)


def _principals(user) -> list:
    from apps.tasks.services import principals_for

    return principals_for(user)


def sees_district(user) -> bool:
    return any(has_permission(p, perm) for p in _principals(user) for perm in DISTRICT_PERMISSIONS)


def own_direction_ids(user) -> list:
    return [p.direction_id for p in _principals(user) if p.direction_id]


def managed_direction(user) -> Direction:
    """The cabinet ``user`` manages."""
    for principal in _principals(user):
        if principal.direction_id and has_permission(principal, Perm.MANAGE_CABINET):
            return principal.direction
    raise WorkflowForbidden("Kabinetni boshqarishga ruxsat yo'q.")


def visible_directions(user) -> QuerySet[Direction]:
    if sees_district(user):
        return Direction.objects.all()
    # Executors also need the names of the cabinets that gave them a task.
    return Direction.objects.filter(
        Q(pk__in=own_direction_ids(user)) | Q(pk__in=user.assigned_tasks.values("direction_id"))
    )


def visible_mahallas(user) -> QuerySet[Mahalla]:
    if sees_district(user):
        return Mahalla.objects.all()
    attached = Mahalla.directions.through.objects.filter(direction_id__in=own_direction_ids(user))
    query = Q(pk__in=attached.values("mahalla_id")) | Q(pk__in=user.assigned_tasks.values("mahalla_id"))
    if user.mahalla_id:
        query |= Q(pk=user.mahalla_id)
    return Mahalla.objects.filter(query)


def visible_organizations(user) -> QuerySet[Organization]:
    if sees_district(user):
        return Organization.objects.all()
    attached = Organization.directions.through.objects.filter(direction_id__in=own_direction_ids(user))
    query = Q(pk__in=attached.values("organization_id")) | Q(pk__in=user.assigned_tasks.values("organization_id"))
    if user.organization_id:
        query |= Q(pk=user.organization_id)
    return Organization.objects.filter(query)


def visible_groups(user) -> QuerySet[TelegramGroup]:
    if sees_district(user):
        return TelegramGroup.objects.all()
    return TelegramGroup.objects.filter(
        Q(direction_id__in=own_direction_ids(user)) | Q(pk__in=user.assigned_tasks.values("group_id"))
    )
