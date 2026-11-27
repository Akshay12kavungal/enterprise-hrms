from .models import AuditLog


def get_client_ip(request):
    if not request:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_audit_event(
    *,
    actor=None,
    module: str,
    action: str,
    entity_type: str,
    entity_id="",
    description: str,
    metadata: dict | None = None,
    request=None,
):
    actor_obj = actor if (actor and getattr(actor, "is_authenticated", False)) else None
    actor_email = getattr(actor_obj, "email", "") if actor_obj else ""
    return AuditLog.objects.create(
        actor=actor_obj,
        actor_email=actor_email,
        module=module,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
        description=description,
        metadata=metadata or {},
        ip_address=get_client_ip(request),
    )
