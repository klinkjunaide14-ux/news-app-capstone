from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (ApprovedArticleLog, Article, CustomUser, Newsletter,
                     Publisher)


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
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
        # The admin saves M2M fields after the model, which would undo the
        # role syncing done in CustomUser.save(), so sync again here.
        super().save_related(request, form, formsets, change)
        form.instance.sync_role_data()


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")
    filter_horizontal = ("editors", "journalists")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "publisher", "approved", "created_at")
    list_filter = ("approved", "publisher")
    search_fields = ("title", "content")


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "created_at")
    filter_horizontal = ("articles",)


@admin.register(ApprovedArticleLog)
class ApprovedArticleLogAdmin(admin.ModelAdmin):
    list_display = ("title", "author_username", "publisher_name",
                    "received_at")
