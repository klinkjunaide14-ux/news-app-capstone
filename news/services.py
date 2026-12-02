"""Actions performed when an editor approves an article."""

import logging

import requests
from django.conf import settings
from django.core.mail import send_mass_mail
from django.db.models import Q

from .models import CustomUser, Role

logger = logging.getLogger(__name__)


def get_subscriber_emails(article):
    """Return the email addresses of readers subscribed to the article's
    journalist or publisher."""
    filters = Q(subscribed_journalists=article.author_id)
    if article.publisher_id:
        filters |= Q(subscribed_publishers=article.publisher_id)
    readers = (
        CustomUser.objects.filter(filters, role=Role.READER)
        .exclude(email="")
        .distinct()
    )
    return list(readers.values_list("email", flat=True))


def email_subscribers(article):
    """Email the approved article to every subscriber. Returns the number
    of emails sent."""
    recipients = get_subscriber_emails(article)
    if not recipients:
        return 0

    source = article.publisher.name if article.publisher else "Independent"
    author = article.author.username if article.author else "Unknown"
    subject = f"New article: {article.title}"
    body = (
        f"{article.title}\n"
        f"By {author} ({source})\n\n"
        f"{article.content}\n"
    )
    # One message per recipient so subscribers never see each other.
    messages = [
        (subject, body, settings.DEFAULT_FROM_EMAIL, [email])
        for email in recipients
    ]
    try:
        return send_mass_mail(messages, fail_silently=False)
    except Exception:  # SMTP and connection errors vary by backend.
        logger.exception("Could not email subscribers for article %s",
                         article.pk)
        return 0


def post_to_approved_endpoint(article):
    """POST the approved article to our own /api/approved/ endpoint.

    Returns True when the endpoint accepted the article.
    """
    payload = {
        "article_id": article.pk,
        "title": article.title,
        "author": article.author.username if article.author else "",
        "publisher": article.publisher.name if article.publisher else "",
    }
    headers = {"X-Internal-Key": settings.APPROVED_ARTICLE_API_KEY}
    try:
        response = requests.post(
            settings.APPROVED_ARTICLE_ENDPOINT,
            json=payload,
            headers=headers,
            timeout=5,
        )
        response.raise_for_status()
        return True
    except requests.RequestException:
        logger.warning("Could not post article %s to %s", article.pk,
                       settings.APPROVED_ARTICLE_ENDPOINT)
        return False


def handle_article_approved(article):
    """Run every action that follows an approval."""
    email_subscribers(article)
    post_to_approved_endpoint(article)
