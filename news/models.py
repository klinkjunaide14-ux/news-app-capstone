"""Database models for the news application."""

from django.contrib.auth.models import AbstractUser, Group
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse


class Role(models.TextChoices):
    """The three user roles. Each role maps to a Group of the same name."""

    READER = "reader", "Reader"
    EDITOR = "editor", "Editor"
    JOURNALIST = "journalist", "Journalist"
    PUBLISHER = "publisher", "Publisher"


class CustomUser(AbstractUser):
    """A user with a role, role-based group membership and subscriptions.

    Reader-only fields:
        subscribed_publishers, subscribed_journalists
    Journalist-only data (reverse relations):
        articles (Article.author), newsletters (Newsletter.author)

    When a user is a journalist the reader fields are cleared (the
    many-to-many equivalent of ``None``) and vice versa.
    """

    role = models.CharField(
        max_length=20, choices=Role.choices, default=Role.READER
    )
    subscribed_publishers = models.ManyToManyField(
        "Publisher", blank=True, related_name="subscribers"
    )
    subscribed_journalists = models.ManyToManyField(
        "self",
        blank=True,
        symmetrical=False,
        related_name="subscribers",
        limit_choices_to={"role": Role.JOURNALIST},
    )

    # Convenience role checks used throughout views and permissions.
    @property
    def is_reader(self):
        """Return True if the user has the Reader role."""
        return self.role == Role.READER

    @property
    def is_editor(self):
        """Return True if the user has the Editor role."""
        return self.role == Role.EDITOR

    @property
    def is_journalist(self):
        """Return True if the user has the Journalist role."""
        return self.role == Role.JOURNALIST

    @property
    def is_publisher(self):
        """Return True if the user has the Publisher role."""
        return self.role == Role.PUBLISHER

    def save(self, *args, **kwargs):
        """Save the user, then sync groups and role-specific data."""
        super().save(*args, **kwargs)
        self.sync_role_data()

    def sync_role_data(self):
        """Put the user in the group for their role and clear the fields
        that do not belong to that role."""
        group, _ = Group.objects.get_or_create(name=self.get_role_display())
        self.groups.set([group])

        if not self.is_reader:
            # Only readers hold subscriptions.
            self.subscribed_publishers.clear()
            self.subscribed_journalists.clear()
        if not self.is_journalist:
            # Only journalists own independently published content.
            self.articles.filter(publisher__isnull=True).update(author=None)
            self.newsletters.update(author=None)
        if not self.is_publisher:
            # Only publishers own publications.
            self.owned_publishers.update(owner=None)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class Publisher(models.Model):
    """A curated publication with its own editors and journalists.

    It is owned and managed by a user with the Publisher role, who decides
    which editors and journalists work for it.
    """

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    owner = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_publishers",
        limit_choices_to={"role": Role.PUBLISHER},
    )
    editors = models.ManyToManyField(
        CustomUser,
        blank=True,
        related_name="edited_publishers",
        limit_choices_to={"role": Role.EDITOR},
    )
    journalists = models.ManyToManyField(
        CustomUser,
        blank=True,
        related_name="writing_publishers",
        limit_choices_to={"role": Role.JOURNALIST},
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def get_absolute_url(self):
        return reverse("publisher_detail", args=[self.pk])

    def __str__(self):
        return self.name


class Article(models.Model):
    """A news article written by a journalist.

    ``publisher`` is empty for independent articles and set for publisher
    content; either way the article belongs to a journalist (``author``).
    """

    title = models.CharField(max_length=200)
    content = models.TextField()
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        related_name="articles",
        limit_choices_to={"role": Role.JOURNALIST},
    )
    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="articles",
    )
    approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_articles",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        permissions = [("approve_article", "Can approve articles")]

    @property
    def is_independent(self):
        return self.publisher_id is None

    def clean(self):
        """A publisher article must be written by one of its journalists."""
        if (
            self.publisher_id
            and self.author_id
            and not self.publisher.journalists.filter(
                pk=self.author_id
            ).exists()
        ):
            raise ValidationError(
                {"publisher": "You are not a journalist for this publisher."}
            )

    def get_absolute_url(self):
        return reverse("article_detail", args=[self.pk])

    def __str__(self):
        return self.title


class Newsletter(models.Model):
    """A curated collection of articles."""

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        related_name="newsletters",
    )
    articles = models.ManyToManyField(
        Article, blank=True, related_name="newsletters"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def get_absolute_url(self):
        return reverse("newsletter_detail", args=[self.pk])

    def __str__(self):
        return self.title


class ApprovedArticleLog(models.Model):
    """A record written by POST /api/approved/ for every approved article.

    This simulates sharing the article with an external service.
    """

    article = models.ForeignKey(
        Article,
        on_delete=models.SET_NULL,
        null=True,
        related_name="approval_logs",
    )
    title = models.CharField(max_length=200)
    author_username = models.CharField(max_length=150, blank=True)
    publisher_name = models.CharField(max_length=150, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return f"Approved: {self.title}"
