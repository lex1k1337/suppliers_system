from django.contrib.auth.models import User
from django.db.models.signals import m2m_changed, post_migrate
from django.dispatch import receiver

from .permissions import create_or_update_role_groups, sync_staff_status_for_user


@receiver(post_migrate)
def ensure_role_groups(sender, **kwargs):
    if sender.label != "suppliers":
        return
    create_or_update_role_groups()


@receiver(m2m_changed, sender=User.groups.through)
def sync_staff_flag_on_group_change(instance, action, **kwargs):
    if action not in {"post_add", "post_remove", "post_clear"}:
        return
    sync_staff_status_for_user(instance)
