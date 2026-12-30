from .models import AuditLog

def record(user, action, organization=None):
    last = AuditLog.objects.order_by("id").last()
    prev = last.hash if last else ""
    
    entry = AuditLog.objects.create(
        actor=user,
        actor_name=user.username,
        organization=organization,
        action=action,
        prev_hash = prev,

    )
    entry.hash = entry.compute_hash()
    entry.save(update_fields=["hash"])
def verify_chain():
    prev = ""
    for entry in AuditLog.objects.order_by("id"):
        if entry.prev_hash != prev:
            return False
        if entry.hash != entry.compute_hash():
            return False
        prev = entry.hash
    return True