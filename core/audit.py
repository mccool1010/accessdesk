from .models import AuditLog

def record(user, action, organization=None):
    AuditLog.objects.create(
        actor=user,
        actor_name=user.username,
        organization=organization,
        action=action,
    )