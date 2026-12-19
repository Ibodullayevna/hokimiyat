from .models import AuditEntry


def log_action(
    actor,
    action: str,
    category: str,
    *,
    description: str = "",
    reference: str = "",
    channel: str = "WEB",
    task=None,
    direction=None,
    from_status: str = "",
    to_status: str = "",
    ip_address: str | None = None,
) -> AuditEntry:
    is_user = actor is not None and getattr(actor, "is_authenticated", False)
    return AuditEntry.objects.create(
        actor=actor if is_user else None,
        actor_name=(actor.full_name or actor.username) if is_user else "Tizim",
        action=action,
        category=category,
        description=description or "",
        reference=reference or "",
        channel=channel,
        task=task,
        direction=direction if direction is not None else getattr(task, "direction", None),
        from_status=from_status or "",
        to_status=to_status or "",
        ip_address=ip_address,
    )
