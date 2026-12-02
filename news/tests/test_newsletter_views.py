"""Tests for curating newsletters on the website."""

from django.urls import reverse

from news.models import Newsletter

from .base import NewsTestCase


class NewsletterEditingTests(NewsTestCase):
    """Editors and journalists create newsletters and choose articles."""

    def edit_url(self, newsletter):
        return reverse("newsletter_update", args=[newsletter.pk])

    def test_editor_can_open_edit_page_with_article_checklist(self):
        self.client.force_login(self.editor)
        response = self.client.get(self.edit_url(self.newsletter))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Articles in this newsletter")
        self.assertContains(response, 'type="checkbox"', count=3)

    def test_editor_can_edit_newsletter_and_its_articles(self):
        self.client.force_login(self.editor)
        response = self.client.post(self.edit_url(self.newsletter), {
            "title": "Evening briefing",
            "description": "Updated by an editor",
            "articles": [self.weekly_article.pk,
                         self.independent_article.pk],
        })
        self.assertRedirects(response, self.newsletter.get_absolute_url())
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.title, "Evening briefing")
        self.assertEqual(
            set(self.newsletter.articles.values_list("pk", flat=True)),
            {self.weekly_article.pk, self.independent_article.pk})

    def test_editor_can_create_newsletter_with_articles(self):
        self.client.force_login(self.editor)
        response = self.client.post(reverse("newsletter_create"), {
            "title": "Editor's picks", "description": "",
            "articles": [self.daily_article.pk, self.weekly_article.pk],
        })
        newsletter = Newsletter.objects.get(title="Editor's picks")
        self.assertRedirects(response, newsletter.get_absolute_url())
        self.assertEqual(newsletter.author, self.editor)
        self.assertEqual(newsletter.articles.count(), 2)

    def test_create_form_only_offers_approved_articles(self):
        self.client.force_login(self.journalist)
        response = self.client.get(reverse("newsletter_create"))
        self.assertContains(response, "Daily news")
        self.assertNotContains(response, "Draft (")

    def test_draft_cannot_be_curated(self):
        self.client.force_login(self.journalist)
        response = self.client.post(reverse("newsletter_create"), {
            "title": "Sneaky", "articles": [self.draft.pk],
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Newsletter.objects.filter(title="Sneaky").exists())

    def test_create_form_explains_when_no_articles_are_approved(self):
        from news.models import Article

        Article.objects.update(approved=False)
        self.client.force_login(self.journalist)
        response = self.client.get(reverse("newsletter_create"))
        self.assertContains(response, "There are no approved articles yet")

    def test_other_journalist_cannot_edit(self):
        self.client.force_login(self.other_journalist)
        response = self.client.get(self.edit_url(self.newsletter))
        self.assertEqual(response.status_code, 403)

    def test_reader_and_publisher_cannot_create(self):
        for user in (self.reader, self.publisher_user):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(reverse("newsletter_create"))
                self.assertEqual(response.status_code, 403)

    def test_list_shows_edit_link_to_editor_only(self):
        edit_link = self.edit_url(self.newsletter)
        self.client.force_login(self.editor)
        self.assertContains(self.client.get(reverse("newsletter_list")),
                            edit_link)
        self.client.force_login(self.reader)
        self.assertNotContains(self.client.get(reverse("newsletter_list")),
                               edit_link)


class NewsletterDisplayTests(NewsTestCase):
    def test_reader_sees_curated_articles(self):
        self.newsletter.articles.add(self.weekly_article)
        self.client.force_login(self.reader)
        response = self.client.get(self.newsletter.get_absolute_url())
        self.assertContains(response, "Articles in this newsletter")
        self.assertContains(response, "Daily news")
        self.assertContains(response, "Weekly news")
        self.assertNotContains(response, "Independent piece")
        self.assertNotContains(response, "Remove from newsletter")


class AddAndRemoveArticleTests(NewsTestCase):
    def add_url(self, article):
        return reverse("add_article_to_newsletter", args=[article.pk])

    def test_article_page_offers_editable_newsletters(self):
        self.client.force_login(self.editor)
        response = self.client.get(self.weekly_article.get_absolute_url())
        self.assertContains(response, "Add to newsletter")
        self.assertContains(response, "Morning briefing")

    def test_editor_adds_article_from_article_page(self):
        self.client.force_login(self.editor)
        response = self.client.post(self.add_url(self.weekly_article),
                                    {"newsletter": self.newsletter.pk})
        self.assertRedirects(response,
                             self.weekly_article.get_absolute_url())
        self.assertTrue(self.newsletter.articles.filter(
            pk=self.weekly_article.pk).exists())

    def test_journalist_cannot_add_to_someone_elses_newsletter(self):
        self.client.force_login(self.other_journalist)
        response = self.client.post(self.add_url(self.weekly_article),
                                    {"newsletter": self.newsletter.pk})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.newsletter.articles.filter(
            pk=self.weekly_article.pk).exists())

    def test_draft_cannot_be_added(self):
        self.client.force_login(self.editor)
        response = self.client.post(self.add_url(self.draft),
                                    {"newsletter": self.newsletter.pk})
        self.assertEqual(response.status_code, 404)

    def test_reader_cannot_add(self):
        self.client.force_login(self.reader)
        response = self.client.post(self.add_url(self.weekly_article),
                                    {"newsletter": self.newsletter.pk})
        self.assertEqual(response.status_code, 403)

    def test_editor_removes_article(self):
        self.client.force_login(self.editor)
        response = self.client.post(reverse(
            "remove_article_from_newsletter",
            args=[self.newsletter.pk, self.daily_article.pk]))
        self.assertRedirects(response, self.newsletter.get_absolute_url())
        self.assertFalse(self.newsletter.articles.exists())

    def test_reader_cannot_remove_article(self):
        self.client.force_login(self.reader)
        response = self.client.post(reverse(
            "remove_article_from_newsletter",
            args=[self.newsletter.pk, self.daily_article.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(self.newsletter.articles.exists())
