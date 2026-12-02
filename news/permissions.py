"""Role-based permissions for the REST API."""

from django.conf import settings
from rest_framework.permissions import SAFE_METHODS, BasePermission

from . import access


class IsEditor(BasePermission):
    message = "Only editors can do this."

    def has_permission(self, request, view):
        return access.is_editor(request.user)


class PublisherPermission(BasePermission):
    """Everyone authenticated can view publications. Only Publisher users
    create them, and only the owner updates or deletes one."""

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.is_publisher

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return access.can_manage_publisher(request.user, obj)


class ContentPermission(BasePermission):
    """Shared rules for articles and newsletters.

    * Readers (and everyone authenticated) can view.
    * Only journalists can create (POST).
    * Editors can update/delete anything; journalists only their own.
    """

    # Names of the access functions that decide creation and edits.
    create_check = "can_create_content"
    edit_check = None

    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        if request.method == "POST":
            return getattr(access, self.create_check)(user)
        return user.is_editor or user.is_journalist

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return getattr(access, self.edit_check)(request.user, obj)


class ArticlePermission(ContentPermission):
    edit_check = "can_edit_article"


class NewsletterPermission(ContentPermission):
    """Journalists and editors create newsletters; editors change any of
    them and journalists their own."""

    create_check = "can_create_newsletter"
    edit_check = "can_edit_newsletter"


class HasInternalApprovalKey(BasePermission):
    """Lets the approval signal write to /api/approved/ using the shared
    key in settings, without a user token."""

    message = "A valid X-Internal-Key header is required."

    def has_permission(self, request, view):
        key = request.headers.get("X-Internal-Key", "")
        return bool(key) and key == settings.APPROVED_ARTICLE_API_KEY
