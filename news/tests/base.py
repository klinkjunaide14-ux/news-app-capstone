"""Shared fixtures for the test suite."""

from unittest import mock

from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from news.models import Article, CustomUser, Newsletter, Publisher, Role


class NewsTestCase(APITestCase):
    """Creates one user per role, two publishers and a mix of articles.

    ``requests.post`` (the call to /api/approved/) is mocked for every
    test so the suite never makes a real network request.
    """

    def setUp(self):
        patcher = mock.patch("news.services.requests.post")
        self.mock_post = patcher.start()
        self.mock_post.return_value.raise_for_status.return_value = None
        self.addCleanup(patcher.stop)

        self.reader = self.make_user("reader", Role.READER)
        self.other_reader = self.make_user("reader2", Role.READER)
        self.editor = self.make_user("editor", Role.EDITOR)
        self.journalist = self.make_user("journo", Role.JOURNALIST)
        self.other_journalist = self.make_user("journo2", Role.JOURNALIST)
        self.publisher_user = self.make_user("owner", Role.PUBLISHER)
        self.other_publisher_user = self.make_user("owner2", Role.PUBLISHER)

        # The Daily is run by publisher_user and has an editor; The Weekly
        # has no editor assigned.
        self.daily = Publisher.objects.create(
            name="The Daily", owner=self.publisher_user)
        self.daily.journalists.add(self.journalist)
        self.daily.editors.add(self.editor)
        self.weekly = Publisher.objects.create(name="The Weekly")
        self.weekly.journalists.add(self.other_journalist)

        # Approved articles: one per publisher, one independent.
        self.daily_article = self.make_article(
            "Daily news", self.journalist, self.daily, approved=True)
        self.weekly_article = self.make_article(
            "Weekly news", self.other_journalist, self.weekly, approved=True)
        self.independent_article = self.make_article(
            "Independent piece", self.other_journalist, approved=True)
        # Not yet approved.
        self.draft = self.make_article("Draft", self.journalist, self.daily)

        self.newsletter = Newsletter.objects.create(
            title="Morning briefing", author=self.journalist)
        self.newsletter.articles.add(self.daily_article)

        # Approvals above already triggered the signal; reset the mock.
        self.mock_post.reset_mock()

    @staticmethod
    def make_user(username, role):
        return CustomUser.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="pass12345!",
            role=role,
        )

    @staticmethod
    def make_article(title, author, publisher=None, approved=False):
        return Article.objects.create(
            title=title,
            content=f"Content of {title}",
            author=author,
            publisher=publisher,
            approved=approved,
        )

    def authenticate(self, user):
        """Use token authentication, as a third-party client would."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
