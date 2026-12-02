"""Tests for the REST API: authentication, roles and subscriptions."""

from django.urls import reverse
from rest_framework import status

from news.models import Article, Newsletter, Publisher

from .base import NewsTestCase

ARTICLES_URL = reverse("article-list")
SUBSCRIBED_URL = reverse("article-subscribed")
PENDING_URL = reverse("article-pending")
NEWSLETTERS_URL = reverse("newsletter-list")


def article_url(article):
    return reverse("article-detail", args=[article.pk])


def titles(response):
    return {item["title"] for item in response.data}


class AuthenticationTests(NewsTestCase):
    def test_token_endpoint_returns_token(self):
        response = self.client.post(
            reverse("api_token"),
            {"username": "reader", "password": "pass12345!"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("token", response.data)

    def test_token_endpoint_rejects_bad_password(self):
        response = self.client.post(
            reverse("api_token"),
            {"username": "reader", "password": "wrong"},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_anonymous_request_is_rejected(self):
        response = self.client.get(ARTICLES_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
        response = self.client.get(ARTICLES_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_every_role_can_list_articles(self):
        for user in (self.reader, self.editor, self.journalist):
            with self.subTest(role=user.role):
                self.authenticate(user)
                response = self.client.get(ARTICLES_URL)
                self.assertEqual(response.status_code, status.HTTP_200_OK)


class ArticleListTests(NewsTestCase):
    def test_list_returns_only_approved_articles(self):
        self.authenticate(self.editor)
        response = self.client.get(ARTICLES_URL)
        self.assertEqual(
            titles(response),
            {"Daily news", "Weekly news", "Independent piece"},
        )

    def test_retrieve_single_approved_article(self):
        self.authenticate(self.reader)
        response = self.client.get(article_url(self.daily_article))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Daily news")
        self.assertEqual(response.data["publisher_name"], "The Daily")

    def test_reader_cannot_retrieve_unapproved_article(self):
        self.authenticate(self.reader)
        response = self.client.get(article_url(self.draft))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_author_can_retrieve_own_draft(self):
        self.authenticate(self.journalist)
        response = self.client.get(article_url(self.draft))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_retrieve_missing_article_returns_404(self):
        self.authenticate(self.reader)
        response = self.client.get(reverse("article-detail", args=[9999]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class SubscribedArticleTests(NewsTestCase):
    def test_reader_with_publisher_subscription(self):
        self.reader.subscribed_publishers.add(self.daily)
        self.authenticate(self.reader)
        response = self.client.get(SUBSCRIBED_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # The Daily's draft is not approved, so only one article.
        self.assertEqual(titles(response), {"Daily news"})

    def test_reader_with_journalist_subscription(self):
        self.reader.subscribed_journalists.add(self.other_journalist)
        self.authenticate(self.reader)
        response = self.client.get(SUBSCRIBED_URL)
        # Both the Weekly article and the independent piece.
        self.assertEqual(titles(response),
                         {"Weekly news", "Independent piece"})

    def test_overlapping_subscriptions_are_not_duplicated(self):
        self.reader.subscribed_publishers.add(self.weekly)
        self.reader.subscribed_journalists.add(self.other_journalist)
        self.authenticate(self.reader)
        response = self.client.get(SUBSCRIBED_URL)
        self.assertEqual(len(response.data), 2)

    def test_reader_without_subscriptions_gets_empty_list(self):
        self.authenticate(self.other_reader)
        response = self.client.get(SUBSCRIBED_URL)
        self.assertEqual(response.data, [])

    def test_subscriptions_belong_to_requesting_reader_only(self):
        self.reader.subscribed_publishers.add(self.daily)
        self.authenticate(self.other_reader)
        response = self.client.get(SUBSCRIBED_URL)
        self.assertEqual(response.data, [])

    def test_anonymous_cannot_view_subscribed(self):
        response = self.client.get(SUBSCRIBED_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ArticleCreateTests(NewsTestCase):
    def test_journalist_can_create_independent_article(self):
        self.authenticate(self.journalist)
        response = self.client.post(
            ARTICLES_URL, {"title": "New", "content": "Body"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        article = Article.objects.get(pk=response.data["id"])
        self.assertEqual(article.author, self.journalist)
        self.assertFalse(article.approved)
        self.assertTrue(article.is_independent)

    def test_journalist_can_create_article_for_own_publisher(self):
        self.authenticate(self.journalist)
        response = self.client.post(
            ARTICLES_URL,
            {"title": "New", "content": "Body", "publisher": self.daily.pk},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["publisher"], self.daily.pk)

    def test_journalist_cannot_create_for_other_publisher(self):
        self.authenticate(self.journalist)
        response = self.client.post(
            ARTICLES_URL,
            {"title": "New", "content": "Body", "publisher": self.weekly.pk},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_journalist_cannot_self_approve(self):
        self.authenticate(self.journalist)
        response = self.client.post(
            ARTICLES_URL,
            {"title": "New", "content": "Body", "approved": True},
        )
        self.assertFalse(response.data["approved"])

    def test_missing_fields_are_rejected(self):
        self.authenticate(self.journalist)
        response = self.client.post(ARTICLES_URL, {"title": ""})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("content", response.data)

    def test_reader_cannot_create_article(self):
        self.authenticate(self.reader)
        response = self.client.post(
            ARTICLES_URL, {"title": "New", "content": "Body"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_cannot_create_article(self):
        self.authenticate(self.editor)
        response = self.client.post(
            ARTICLES_URL, {"title": "New", "content": "Body"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class ArticleUpdateDeleteTests(NewsTestCase):
    def test_journalist_can_update_own_article(self):
        self.authenticate(self.journalist)
        response = self.client.put(
            article_url(self.draft),
            {"title": "Updated", "content": "New body"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.title, "Updated")

    def test_journalist_cannot_update_others_article(self):
        self.authenticate(self.journalist)
        response = self.client.put(
            article_url(self.weekly_article),
            {"title": "Hijacked", "content": "x"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_update_article_of_own_publication(self):
        self.authenticate(self.editor)
        response = self.client.put(
            article_url(self.daily_article),
            {"title": "Edited", "content": "Edited body"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_editor_can_update_independent_article(self):
        self.authenticate(self.editor)
        response = self.client.put(
            article_url(self.independent_article),
            {"title": "Edited", "content": "Edited body"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_editor_cannot_update_other_publications_article(self):
        self.authenticate(self.editor)
        response = self.client.put(
            article_url(self.weekly_article),
            {"title": "Edited", "content": "Edited body"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_publisher_cannot_update_article(self):
        self.authenticate(self.publisher_user)
        response = self.client.put(
            article_url(self.daily_article),
            {"title": "No", "content": "No"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reader_cannot_update_article(self):
        self.authenticate(self.reader)
        response = self.client.put(
            article_url(self.daily_article),
            {"title": "No", "content": "No"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_delete_article(self):
        self.authenticate(self.editor)
        response = self.client.delete(article_url(self.daily_article))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            Article.objects.filter(pk=self.daily_article.pk).exists())

    def test_journalist_can_delete_own_article(self):
        self.authenticate(self.journalist)
        response = self.client.delete(article_url(self.draft))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_journalist_cannot_delete_others_article(self):
        self.authenticate(self.journalist)
        response = self.client.delete(article_url(self.weekly_article))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reader_cannot_delete_article(self):
        self.authenticate(self.reader)
        response = self.client.delete(article_url(self.daily_article))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(
            Article.objects.filter(pk=self.daily_article.pk).exists())


class ApprovalApiTests(NewsTestCase):
    def approve_url(self, article):
        return reverse("article-approve", args=[article.pk])

    def test_editor_can_approve(self):
        self.authenticate(self.editor)
        response = self.client.post(self.approve_url(self.draft))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.approved)
        self.assertEqual(self.draft.approved_by, self.editor)

    def test_editor_cannot_approve_other_publications_article(self):
        weekly_draft = self.make_article(
            "Weekly draft", self.other_journalist, self.weekly)
        self.authenticate(self.editor)
        response = self.client.post(self.approve_url(weekly_draft))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        weekly_draft.refresh_from_db()
        self.assertFalse(weekly_draft.approved)

    def test_editor_can_approve_independent_article(self):
        draft = self.make_article("Indie draft", self.other_journalist)
        self.authenticate(self.editor)
        response = self.client.post(self.approve_url(draft))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_publisher_cannot_approve(self):
        self.authenticate(self.publisher_user)
        response = self.client.post(self.approve_url(self.draft))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_approving_twice_fails(self):
        self.authenticate(self.editor)
        response = self.client.post(self.approve_url(self.daily_article))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_journalist_cannot_approve(self):
        self.authenticate(self.journalist)
        response = self.client.post(self.approve_url(self.draft))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.draft.refresh_from_db()
        self.assertFalse(self.draft.approved)

    def test_reader_cannot_approve(self):
        self.authenticate(self.reader)
        response = self.client.post(self.approve_url(self.draft))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_sees_pending_queue(self):
        self.authenticate(self.editor)
        response = self.client.get(PENDING_URL)
        self.assertEqual(titles(response), {"Draft"})

    def test_reader_cannot_see_pending_queue(self):
        self.authenticate(self.reader)
        response = self.client.get(PENDING_URL)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class NewsletterApiTests(NewsTestCase):
    def newsletter_url(self, newsletter):
        return reverse("newsletter-detail", args=[newsletter.pk])

    def test_reader_can_list_and_view_newsletters(self):
        self.authenticate(self.reader)
        response = self.client.get(NEWSLETTERS_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(titles(response), {"Morning briefing"})
        response = self.client.get(self.newsletter_url(self.newsletter))
        self.assertEqual(response.data["articles"], [self.daily_article.pk])

    def test_journalist_can_create_newsletter(self):
        self.authenticate(self.journalist)
        response = self.client.post(
            NEWSLETTERS_URL,
            {"title": "Weekly wrap", "description": "Best of the week",
             "articles": [self.daily_article.pk, self.weekly_article.pk]},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        newsletter = Newsletter.objects.get(pk=response.data["id"])
        self.assertEqual(newsletter.author, self.journalist)
        self.assertEqual(newsletter.articles.count(), 2)

    def test_newsletter_cannot_include_unapproved_article(self):
        self.authenticate(self.journalist)
        response = self.client.post(
            NEWSLETTERS_URL,
            {"title": "Sneaky", "articles": [self.draft.pk]},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_editor_can_create_newsletter(self):
        self.authenticate(self.editor)
        response = self.client.post(
            NEWSLETTERS_URL,
            {"title": "Editor's picks", "articles": [self.weekly_article.pk]},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["author"]["username"], "editor")

    def test_editor_can_change_newsletter_articles(self):
        self.authenticate(self.editor)
        response = self.client.patch(
            self.newsletter_url(self.newsletter),
            {"articles": [self.weekly_article.pk,
                          self.independent_article.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(self.newsletter.articles.values_list("pk", flat=True)),
            {self.weekly_article.pk, self.independent_article.pk})

    def test_publisher_cannot_create_newsletter(self):
        self.authenticate(self.publisher_user)
        response = self.client.post(NEWSLETTERS_URL, {"title": "Nope"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reader_cannot_create_newsletter(self):
        self.authenticate(self.reader)
        response = self.client.post(NEWSLETTERS_URL, {"title": "Nope"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_update_and_delete_newsletter(self):
        self.authenticate(self.editor)
        response = self.client.patch(
            self.newsletter_url(self.newsletter), {"title": "Renamed"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.delete(self.newsletter_url(self.newsletter))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_other_journalist_cannot_edit_newsletter(self):
        self.authenticate(self.other_journalist)
        response = self.client.patch(
            self.newsletter_url(self.newsletter), {"title": "Mine now"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reader_cannot_delete_newsletter(self):
        self.authenticate(self.reader)
        response = self.client.delete(self.newsletter_url(self.newsletter))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class PublisherApiTests(NewsTestCase):
    def test_list_publishers(self):
        self.authenticate(self.reader)
        response = self.client.get(reverse("publisher-list"))
        self.assertEqual({p["name"] for p in response.data},
                         {"The Daily", "The Weekly"})

    def test_publisher_can_create_publication(self):
        self.authenticate(self.publisher_user)
        response = self.client.post(
            reverse("publisher-list"),
            {"name": "The Evening", "editor_ids": [self.editor.pk],
             "journalist_ids": [self.journalist.pk]},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        publication = Publisher.objects.get(name="The Evening")
        self.assertEqual(publication.owner, self.publisher_user)
        self.assertEqual(list(publication.editors.all()), [self.editor])

    def test_staff_must_have_matching_role(self):
        self.authenticate(self.publisher_user)
        response = self.client.post(
            reverse("publisher-list"),
            {"name": "Mixed up", "editor_ids": [self.reader.pk]},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_other_roles_cannot_create_publication(self):
        for user in (self.reader, self.editor, self.journalist):
            with self.subTest(role=user.role):
                self.authenticate(user)
                response = self.client.post(reverse("publisher-list"),
                                            {"name": f"By {user.role}"})
                self.assertEqual(response.status_code,
                                 status.HTTP_403_FORBIDDEN)

    def test_owner_can_assign_editors(self):
        self.authenticate(self.publisher_user)
        response = self.client.patch(
            reverse("publisher-detail", args=[self.daily.pk]),
            {"editor_ids": []}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(self.daily.editors.exists())

    def test_non_owner_cannot_manage_publication(self):
        self.authenticate(self.other_publisher_user)
        response = self.client.patch(
            reverse("publisher-detail", args=[self.daily.pk]),
            {"name": "Taken over"}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_publisher_sees_own_publications_drafts(self):
        self.authenticate(self.publisher_user)
        response = self.client.get(article_url(self.draft))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.authenticate(self.other_publisher_user)
        response = self.client.get(article_url(self.draft))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
