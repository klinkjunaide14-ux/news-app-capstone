"""Application configuration for the ``news`` app."""

from django.apps import AppConfig


class NewsConfig(AppConfig):
    """App config that wires up the news app's signal handlers."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "news"

    def ready(self):
        """Import the signals module so its handlers are connected.

        Handlers cover approval notifications and role group setup.
        """
        from . import signals  # noqa: F401
