from .models import AuditLog


def log_action(request, action, instance=None, detail=""):
    """Every write goes through here. Never raises: audit must not break a request."""
    try:
        user = request.user if request.user.is_authenticated else None
        AuditLog.objects.create(
            tenant_id=getattr(user, "tenant_id", None) if user else None,
            user=user,
            action=action,
            entity=type(instance).__name__ if instance else "",
            entity_id=getattr(instance, "id", None) if instance else None,
            detail=detail or "",
        )
    except Exception:
        pass