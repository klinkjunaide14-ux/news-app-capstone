"""Signal handlers (Option 1 of the brief: Django signals).

pre_save remembers whether the article was already approved, and
post_save fires the approval actions only when ``approved`` changes from
False to True.
"""

from django.db.models.signals import post_migrate, post_save, pre_save
from django.dispatch import receiver

from .models import Article
from .roles import create_role_groups
from .services import handle_article_approved


@receiver(post_migrate)
def setup_role_groups(sender, **kwargs):
    """Create the role groups once the news app's tables exist."""
    if sender.name == "news":
        create_role_groups()


@receiver(pre_save, sender=Article)
def remember_previous_approval(sender, instance, **kwargs):
    if instance.pk:
        previous = (
            Article.objects.filter(pk=instance.pk)
            .values_list("approved", flat=True)
            .first()
        )
        instance._was_approved = bool(previous)
    else:
        instance._was_approved = False


@receiver(post_save, sender=Article)
def notify_on_approval(sender, instance, **kwargs):
    if instance.approved and not getattr(instance, "_was_approved", False):
        handle_article_approved(instance)
        instance._was_approved = True
