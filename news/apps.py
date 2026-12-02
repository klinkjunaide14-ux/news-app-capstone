from django.apps import AppConfig


class NewsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "news"

    def ready(self):
        # Connect signal handlers (approval notifications, group setup).
        from . import signals  # noqa: F401
