from django.contrib.admin.models import LogEntry
from django.db.models.signals import post_save
from django.dispatch import receiver

from .audit import record


@receiver(post_save, sender=LogEntry)
def copy_admin_change_to_audit_log(sender, instance, created, **kwargs):
    if not created:
        return
    verb = {1: "added", 2: "changed", 3: "deleted"}[instance.action_flag]
    details = instance.get_change_message()
    record(instance.user, f"admin site {verb} {instance.content_type.name} '{instance.object_repr}' {details}".strip())