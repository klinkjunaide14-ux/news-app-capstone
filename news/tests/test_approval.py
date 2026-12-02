"""Tests for the approval signal (email + /api/approved/) and the
/api/approved/ endpoint itself."""

from django.core import mail
from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from news.models import ApprovedArticleLog

from .base import NewsTestCase

APPROVED_URL = reverse("api_approved")


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ApprovalSignalTests(NewsTestCase):
    def approve(self, article):
        article.approved = True
        article.approved_by = self.editor
        article.save()

    def test_approval_emails_publisher_subscribers(self):
        self.reader.subscribed_publishers.add(self.daily)
        self.approve(self.draft)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["reader@example.com"])
        self.assertIn("Draft", mail.outbox[0].subject)

    def test_approval_emails_journalist_subscribers(self):
        self.other_reader.subscribed_journalists.add(self.journalist)
        self.approve(self.draft)
        self.assertEqual([m.to for m in mail.outbox],
                         [["reader2@example.com"]])

    def test_reader_subscribed_twice_gets_one_email(self):
        self.reader.subscribed_publishers.add(self.daily)
        self.reader.subscribed_journalists.add(self.journalist)
        self.approve(self.draft)
        self.assertEqual(len(mail.outbox), 1)

    def test_unsubscribed_readers_get_no_email(self):
        self.reader.subscribed_publishers.add(self.weekly)
        self.approve(self.draft)
        self.assertEqual(mail.outbox, [])

    def test_approval_posts_to_approved_endpoint(self):
        self.approve(self.draft)
        self.mock_post.assert_called_once()
        _, kwargs = self.mock_post.call_args
        self.assertEqual(kwargs["json"]["article_id"], self.draft.pk)
        self.assertEqual(kwargs["json"]["publisher"], "The Daily")
        self.assertIn("X-Internal-Key", kwargs["headers"])

    def test_saving_unapproved_article_does_nothing(self):
        self.reader.subscribed_publishers.add(self.daily)
        self.draft.title = "Still a draft"
        self.draft.save()
        self.assertEqual(mail.outbox, [])
        self.mock_post.assert_not_called()

    def test_resaving_approved_article_does_not_notify_again(self):
        self.reader.subscribed_publishers.add(self.daily)
        self.daily_article.title = "Corrected title"
        self.daily_article.save()
        self.assertEqual(mail.outbox, [])
        self.mock_post.assert_not_called()

    def test_endpoint_failure_does_not_break_approval(self):
        import requests

        self.mock_post.side_effect = requests.ConnectionError("down")
        self.approve(self.draft)
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.approved)

    def test_web_approval_view_triggers_signal(self):
        self.reader.subscribed_publishers.add(self.daily)
        self.client.force_login(self.editor)
        response = self.client.post(
            reverse("approve_article", args=[self.draft.pk]))
        self.assertRedirects(response, reverse("pending_articles"))
        self.assertEqual(len(mail.outbox), 1)
        self.mock_post.assert_called_once()

    def test_web_approval_view_forbidden_for_journalist(self):
        self.client.force_login(self.journalist)
        response = self.client.post(
            reverse("approve_article", args=[self.draft.pk]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.mock_post.assert_not_called()


@override_settings(APPROVED_ARTICLE_API_KEY="test-key")
class ApprovedEndpointTests(NewsTestCase):
    def payload(self):
        return {"article_id": self.daily_article.pk, "title": "Daily news",
                "author": "journo", "publisher": "The Daily"}

    def test_post_with_valid_key_creates_log(self):
        response = self.client.post(APPROVED_URL, self.payload(),
                                    format="json",
                                    HTTP_X_INTERNAL_KEY="test-key")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        log = ApprovedArticleLog.objects.get()
        self.assertEqual(log.article, self.daily_article)
        self.assertEqual(log.publisher_name, "The Daily")

    def test_post_without_key_is_rejected(self):
        response = self.client.post(APPROVED_URL, self.payload(),
                                    format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(ApprovedArticleLog.objects.exists())

    def test_post_with_wrong_key_is_rejected(self):
        response = self.client.post(APPROVED_URL, self.payload(),
                                    format="json",
                                    HTTP_X_INTERNAL_KEY="wrong")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_post_with_unknown_article_is_rejected(self):
        payload = self.payload()
        payload["article_id"] = 9999
        response = self.client.post(APPROVED_URL, payload, format="json",
                                    HTTP_X_INTERNAL_KEY="test-key")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_editor_can_list_log(self):
        ApprovedArticleLog.objects.create(article=self.daily_article,
                                          title="Daily news")
        self.authenticate(self.editor)
        response = self.client.get(APPROVED_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_reader_cannot_list_log(self):
        self.authenticate(self.reader)
        response = self.client.get(APPROVED_URL)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
