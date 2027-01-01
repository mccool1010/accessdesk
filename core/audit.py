from django.db import transaction

from .models import AuditChainHead, AuditLog


def record(user, action, organization=None):
    with transaction.atomic():
        head, _ = AuditChainHead.objects.select_for_update().get_or_create(pk=1)
        entry = AuditLog.objects.create(
            actor=user,
            actor_name=user.username,
            organization=organization,
            action=action,
            prev_hash=head.last_hash,
        )
        entry.hash = entry.compute_hash()
        entry.save(update_fields=["hash"])
        head.last_hash = entry.hash
        head.save(update_fields=["last_hash"])


def verify_chain():
    prev = ""
    for entry in AuditLog.objects.order_by("id"):
        if entry.prev_hash != prev:
            return False
        if entry.hash != entry.compute_hash():
            return False
        prev = entry.hash
    head = AuditChainHead.objects.filter(pk=1).first()
    return head is not None and head.last_hash == prev
