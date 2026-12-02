"""DRF serializers for Article, User, Newsletter and Publisher."""

from rest_framework import serializers

from .models import (ApprovedArticleLog, Article, CustomUser, Newsletter,
                     Publisher, Role)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ("id", "username", "role")
        read_only_fields = fields


class PublisherSerializer(serializers.ModelSerializer):
    """Staff are shown as nested users and written as lists of user ids,
    restricted to users with the matching role."""

    owner = UserSerializer(read_only=True)
    editors = UserSerializer(many=True, read_only=True)
    journalists = UserSerializer(many=True, read_only=True)
    editor_ids = serializers.PrimaryKeyRelatedField(
        source="editors", many=True, write_only=True, required=False,
        queryset=CustomUser.objects.filter(role=Role.EDITOR),
    )
    journalist_ids = serializers.PrimaryKeyRelatedField(
        source="journalists", many=True, write_only=True, required=False,
        queryset=CustomUser.objects.filter(role=Role.JOURNALIST),
    )

    class Meta:
        model = Publisher
        fields = ("id", "name", "description", "owner", "editors",
                  "journalists", "editor_ids", "journalist_ids")


class ArticleSerializer(serializers.ModelSerializer):
    """The author is always the requesting journalist and approval only
    happens through the approve endpoint, so both are read-only here."""

    author = UserSerializer(read_only=True)
    approved_by = UserSerializer(read_only=True)
    publisher = serializers.PrimaryKeyRelatedField(
        queryset=Publisher.objects.all(), required=False, allow_null=True
    )
    publisher_name = serializers.CharField(
        source="publisher.name", read_only=True, default=None
    )

    class Meta:
        model = Article
        fields = (
            "id", "title", "content", "author", "publisher",
            "publisher_name", "approved", "approved_by", "created_at",
            "updated_at",
        )
        read_only_fields = ("approved", "created_at", "updated_at")

    def validate_publisher(self, publisher):
        """A journalist can only publish for publishers they belong to."""
        if publisher is None:
            return publisher
        # On update the author is the existing one; on create it is the
        # requesting journalist.
        author = (
            self.instance.author if self.instance
            else self.context["request"].user
        )
        if author is None or not publisher.journalists.filter(
            pk=author.pk
        ).exists():
            raise serializers.ValidationError(
                "The author is not a journalist for this publisher."
            )
        return publisher


class NewsletterSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)
    articles = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Article.objects.filter(approved=True),
        required=False,
    )

    class Meta:
        model = Newsletter
        fields = ("id", "title", "description", "author", "articles",
                  "created_at")
        read_only_fields = ("created_at",)


class ApprovedArticleLogSerializer(serializers.ModelSerializer):
    """Accepts the payload sent by the approval signal."""

    article_id = serializers.PrimaryKeyRelatedField(
        source="article", queryset=Article.objects.all()
    )
    author = serializers.CharField(
        source="author_username", required=False, allow_blank=True
    )
    publisher = serializers.CharField(
        source="publisher_name", required=False, allow_blank=True
    )

    class Meta:
        model = ApprovedArticleLog
        fields = ("id", "article_id", "title", "author", "publisher",
                  "received_at")
        read_only_fields = ("received_at",)
