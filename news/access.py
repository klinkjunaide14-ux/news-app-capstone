"""Access-control rules shared by the web views and the REST API.

Keeping the rules in one place means the website and the API always agree
on who may see or change what. Every view and endpoint calls these
functions on the server, so hiding a button is never the only protection.

Roles:
* Reader     - views approved content, subscribes.
* Journalist - writes articles and newsletters, edits only their own.
* Editor     - reviews, approves, edits and deletes articles that are
               independent or belong to a publication they edit for.
* Publisher  - creates and manages publications and chooses the editors
               and journalists who work for them.
"""

from django.db.models import Q

from .models import Article, Newsletter


def reviewable_articles(user):
    """Articles an editor is responsible for: independent articles and
    articles of publications the editor has been assigned to."""
    if not user.is_authenticated or not user.is_editor:
        return Article.objects.none()
    return Article.objects.filter(
        Q(publisher__isnull=True)
        | Q(publisher__in=user.edited_publishers.all())
    ).select_related("author", "publisher")


def visible_articles(user):
    """Articles a user may open.

    Everyone sees approved articles. On top of that, journalists see their
    own drafts, editors see the drafts they review and publishers see the
    drafts of their own publications.
    """
    articles = Article.objects.select_related("author", "publisher")
    approved = Q(approved=True)
    if not user.is_authenticated:
        return articles.filter(approved)
    if user.is_editor:
        return articles.filter(
            approved
            | Q(publisher__isnull=True)
            | Q(publisher__in=user.edited_publishers.all())
        )
    if user.is_journalist:
        return articles.filter(approved | Q(author=user))
    if user.is_publisher:
        return articles.filter(
            approved | Q(publisher__in=user.owned_publishers.all())
        )
    return articles.filter(approved)


def subscribed_articles(user):
    """Approved articles from the publishers and journalists a reader
    follows."""
    if not user.is_authenticated or not user.is_reader:
        return Article.objects.none()
    return (
        Article.objects.filter(approved=True)
        .filter(
            Q(publisher__in=user.subscribed_publishers.all())
            | Q(author__in=user.subscribed_journalists.all())
        )
        .select_related("author", "publisher")
        .distinct()
    )


def can_create_content(user):
    """Only journalists create articles and newsletters."""
    return user.is_authenticated and user.is_journalist


def is_editor(user):
    return user.is_authenticated and user.is_editor


def can_review_article(user, article):
    """Editors review independent articles and articles of publications
    they edit for."""
    if not is_editor(user):
        return False
    if article.publisher_id is None:
        return True
    return article.publisher.editors.filter(pk=user.pk).exists()


def can_edit_article(user, article):
    """Editors may change articles they review; journalists their own."""
    if not user.is_authenticated:
        return False
    if user.is_editor:
        return can_review_article(user, article)
    return user.is_journalist and article.author_id == user.pk


def can_create_newsletter(user):
    """Journalists and editors create newsletters."""
    return user.is_authenticated and (user.is_journalist or user.is_editor)


def editable_newsletters(user):
    """Newsletters a user may change: all of them for editors, their own
    for journalists."""
    if not user.is_authenticated:
        return Newsletter.objects.none()
    if user.is_editor:
        return Newsletter.objects.all()
    if user.is_journalist:
        return Newsletter.objects.filter(author=user)
    return Newsletter.objects.none()


def can_edit_newsletter(user, newsletter):
    """Editors may change any newsletter; journalists only their own."""
    if not user.is_authenticated:
        return False
    if user.is_editor:
        return True
    return user.is_journalist and newsletter.author_id == user.pk


def can_create_publisher(user):
    return user.is_authenticated and user.is_publisher


def can_manage_publisher(user, publisher):
    """Only the publisher who owns a publication can manage it."""
    return (
        user.is_authenticated
        and user.is_publisher
        and publisher.owner_id == user.pk
    )


def newsletter_queryset():
    return Newsletter.objects.select_related("author").prefetch_related(
        "articles"
    )
