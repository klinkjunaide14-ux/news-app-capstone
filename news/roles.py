"""Role-to-permission mapping and group setup.

These are application roles only. None of them grants ``is_staff`` or
``is_superuser``, so none of them can open the Django admin site.
"""

from django.contrib.auth.models import Group, Permission

# Permission codenames granted to each role's group.
ROLE_PERMISSIONS = {
    "Reader": [
        "view_article",
        "view_newsletter",
        "view_publisher",
    ],
    "Editor": [
        "view_article", "change_article", "delete_article",
        "approve_article",
        "add_newsletter", "view_newsletter", "change_newsletter",
        "delete_newsletter",
        "view_publisher",
    ],
    "Journalist": [
        "add_article", "view_article", "change_article", "delete_article",
        "add_newsletter", "view_newsletter", "change_newsletter",
        "delete_newsletter",
        "view_publisher",
    ],
    "Publisher": [
        "add_publisher", "view_publisher", "change_publisher",
        "delete_publisher",
        "view_article",
        "view_newsletter",
    ],
}


def create_role_groups():
    """Create the Reader, Editor, Journalist and Publisher groups with
    their permissions. Safe to run repeatedly."""
    for group_name, codenames in ROLE_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        permissions = Permission.objects.filter(
            content_type__app_label="news", codename__in=codenames
        )
        group.permissions.set(permissions)
