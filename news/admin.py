"""Django admin configuration for the news application.

Registers every model with the admin site and customises the list views
so that editors and site administrators can manage content quickly.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (ApprovedArticleLog, Article, CustomUser, Newsletter,
                     Publisher)


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Admin for :class:`~news.models.CustomUser` with role and subscriptions.

    Extends Django's built-in ``UserAdmin`` with the ``role`` field and the
    reader subscription fields.
    """

    list_display = ("username", "email", "role", "is_staff")
    list_filter = ("role", "is_staff")
    fieldsets = UserAdmin.fieldsets + (
        ("Role and subscriptions", {
            "fields": ("role", "subscribed_publishers",
                       "subscribed_journalists"),
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Role", {"fields": ("role", "email")}),
    )
    filter_horizontal = ("groups", "user_permissions",
                         "subscribed_publishers", "subscribed_journalists")

    def save_related(self, request, form, formsets, change):
        """Save many-to-many data, then re-sync the user's role data.

        The admin saves M2M fields after the model, which would undo the
        role syncing done in ``CustomUser.save()``, so it is repeated here.
        """
        super().save_related(request, form, formsets, change)
        form.instance.sync_role_data()


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    """Admin for publishers and their editor/journalist staff."""

    list_display = ("name", "created_at")
    filter_horizontal = ("editors", "journalists")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Admin for articles, filterable by approval status and publisher."""

    list_display = ("title", "author", "publisher", "approved", "created_at")
    list_filter = ("approved", "publisher")
    search_fields = ("title", "content")


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    """Admin for newsletters and the articles they bundle."""

    list_display = ("title", "author", "created_at")
    filter_horizontal = ("articles",)


@admin.register(ApprovedArticleLog)
class ApprovedArticleLogAdmin(admin.ModelAdmin):
    """Read-friendly admin for the log of articles shared on approval."""

    list_display = ("title", "author_username", "publisher_name",
                    "received_at")
