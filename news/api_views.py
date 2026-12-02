"""REST API views."""

from django.shortcuts import get_object_or_404
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from . import access
from .models import ApprovedArticleLog, Article, Publisher
from .permissions import (ArticlePermission, HasInternalApprovalKey,
                          IsEditor, NewsletterPermission,
                          PublisherPermission)
from .serializers import (ApprovedArticleLogSerializer, ArticleSerializer,
                          NewsletterSerializer, PublisherSerializer)


class ArticleViewSet(viewsets.ModelViewSet):
    """
    GET    /api/articles/              approved articles
    GET    /api/articles/subscribed/   approved articles from subscriptions
    GET    /api/articles/pending/      articles awaiting approval (editors)
    GET    /api/articles/<id>/         one article
    POST   /api/articles/              create (journalists)
    PUT    /api/articles/<id>/         update (editors / owning journalist)
    DELETE /api/articles/<id>/         delete (editors / owning journalist)
    POST   /api/articles/<id>/approve/ approve (editors)
    """

    serializer_class = ArticleSerializer
    permission_classes = [ArticlePermission]

    def get_queryset(self):
        if self.action == "list":
            return Article.objects.filter(approved=True).select_related(
                "author", "publisher", "approved_by"
            )
        return access.visible_articles(self.request.user)

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(detail=False, methods=["get"])
    def subscribed(self, request):
        articles = access.subscribed_articles(request.user)
        return Response(self.get_serializer(articles, many=True).data)

    @action(detail=False, methods=["get"], permission_classes=[IsEditor])
    def pending(self, request):
        """Unapproved articles this editor is responsible for."""
        articles = access.reviewable_articles(request.user).filter(
            approved=False)
        return Response(self.get_serializer(articles, many=True).data)

    @action(detail=True, methods=["post"], permission_classes=[IsEditor])
    def approve(self, request, pk=None):
        """Approving triggers the post_save signal (email + log)."""
        article = get_object_or_404(Article, pk=pk)
        if not access.can_review_article(request.user, article):
            return Response(
                {"detail": "You are not an editor for this publication."},
                status=status.HTTP_403_FORBIDDEN)
        if article.approved:
            return Response({"detail": "Article is already approved."},
                            status=status.HTTP_400_BAD_REQUEST)
        article.approved = True
        article.approved_by = request.user
        article.save()
        return Response(self.get_serializer(article).data)


class NewsletterViewSet(viewsets.ModelViewSet):
    serializer_class = NewsletterSerializer
    permission_classes = [NewsletterPermission]

    def get_queryset(self):
        return access.newsletter_queryset()

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class PublisherViewSet(viewsets.ModelViewSet):
    """Publications. Publisher users create them and manage their own."""

    queryset = Publisher.objects.select_related("owner").prefetch_related(
        "editors", "journalists")
    serializer_class = PublisherSerializer
    permission_classes = [PublisherPermission]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class ApprovedArticleLogView(generics.ListCreateAPIView):
    """
    POST /api/approved/  log an approved article (internal key required)
    GET  /api/approved/  list the log (editors)
    """

    serializer_class = ApprovedArticleLogSerializer
    queryset = ApprovedArticleLog.objects.all()

    def get_authenticators(self):
        # The internal POST carries no user token or CSRF cookie.
        if self.request.method == "POST":
            return []
        return super().get_authenticators()

    def get_permissions(self):
        if self.request.method == "POST":
            return [HasInternalApprovalKey()]
        return [IsEditor()]
