"""Tests for the custom user model, role groups and website views."""

from django.contrib.auth.models import Group
from django.urls import reverse

from news.models import Article, CustomUser, Publisher, Role

from .base import NewsTestCase


class RoleGroupTests(NewsTestCase):
    def test_users_are_put_in_their_role_group(self):
        self.assertEqual(list(self.reader.groups.values_list("name",
                                                             flat=True)),
                         ["Reader"])
        self.assertTrue(self.editor.groups.filter(name="Editor").exists())
        self.assertTrue(
            self.journalist.groups.filter(name="Journalist").exists())

    def test_group_permissions_match_roles(self):
        self.assertTrue(self.reader.has_perm("news.view_article"))
        self.assertFalse(self.reader.has_perm("news.change_article"))
        self.assertTrue(self.editor.has_perm("news.approve_article"))
        self.assertTrue(self.editor.has_perm("news.delete_newsletter"))
        self.assertFalse(self.editor.has_perm("news.add_article"))
        self.assertTrue(self.journalist.has_perm("news.add_article"))
        self.assertFalse(self.journalist.has_perm("news.approve_article"))
        self.assertTrue(self.publisher_user.has_perm("news.add_publisher"))
        self.assertTrue(
            self.publisher_user.has_perm("news.change_publisher"))
        self.assertFalse(self.publisher_user.has_perm("news.add_article"))
        self.assertFalse(
            self.publisher_user.has_perm("news.approve_article"))
        self.assertFalse(self.editor.has_perm("news.change_publisher"))

    def test_publisher_user_is_in_publisher_group(self):
        self.assertEqual(
            list(self.publisher_user.groups.values_list("name", flat=True)),
            ["Publisher"])

    def test_leaving_publisher_role_releases_publications(self):
        self.publisher_user.role = Role.READER
        self.publisher_user.save()
        self.daily.refresh_from_db()
        self.assertIsNone(self.daily.owner)

    def test_changing_role_moves_group_and_clears_subscriptions(self):
        self.reader.subscribed_publishers.add(self.daily)
        self.reader.subscribed_journalists.add(self.journalist)
        self.reader.role = Role.JOURNALIST
        self.reader.save()
        self.assertEqual(
            list(self.reader.groups.values_list("name", flat=True)),
            ["Journalist"])
        self.assertFalse(self.reader.subscribed_publishers.exists())
        self.assertFalse(self.reader.subscribed_journalists.exists())

    def test_all_three_groups_exist(self):
        self.assertEqual(
            set(Group.objects.values_list("name", flat=True)),
            {"Reader", "Editor", "Journalist", "Publisher"})


class WebViewTests(NewsTestCase):
    def test_home_lists_only_approved_articles(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Daily news")
        self.assertNotContains(response, "Draft")

    def test_pending_page_requires_editor(self):
        self.client.force_login(self.reader)
        response = self.client.get(reverse("pending_articles"))
        self.assertEqual(response.status_code, 403)
        self.client.force_login(self.editor)
        response = self.client.get(reverse("pending_articles"))
        self.assertContains(response, "Draft")

    def test_pending_page_redirects_anonymous_to_login(self):
        response = self.client.get(reverse("pending_articles"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_journalist_can_write_article(self):
        self.client.force_login(self.journalist)
        response = self.client.post(reverse("article_create"), {
            "title": "Web article", "content": "Body",
            "publisher": self.daily.pk,
        })
        article = Article.objects.get(title="Web article")
        self.assertRedirects(response, article.get_absolute_url())
        self.assertEqual(article.author, self.journalist)
        self.assertFalse(article.approved)

    def test_reader_cannot_open_write_page(self):
        self.client.force_login(self.reader)
        response = self.client.get(reverse("article_create"))
        self.assertEqual(response.status_code, 403)

    def test_reader_can_subscribe_and_see_feed(self):
        self.client.force_login(self.reader)
        self.client.post(reverse("toggle_publisher_subscription",
                                 args=[self.weekly.pk]))
        self.assertTrue(
            self.reader.subscribed_publishers.filter(
                pk=self.weekly.pk).exists())
        response = self.client.get(reverse("my_feed"))
        self.assertContains(response, "Weekly news")
        self.assertNotContains(response, "Daily news")

    def test_draft_hidden_from_readers(self):
        self.client.force_login(self.reader)
        response = self.client.get(
            reverse("article_detail", args=[self.draft.pk]))
        self.assertEqual(response.status_code, 404)

    def test_signup_creates_reader_in_group(self):
        response = self.client.post(reverse("signup"), {
            "username": "newbie", "email": "newbie@example.com",
            "role": Role.READER, "password1": "Str0ng-pass-123",
            "password2": "Str0ng-pass-123",
        })
        self.assertRedirects(response, reverse("home"))
        self.assertTrue(Group.objects.get(name="Reader").user_set.filter(
            username="newbie").exists())

    def signup(self, username, role):
        return self.client.post(reverse("signup"), {
            "username": username, "email": f"{username}@example.com",
            "role": role, "password1": "Str0ng-pass-123",
            "password2": "Str0ng-pass-123",
        })

    def test_signup_works_for_every_role(self):
        for role in Role:
            with self.subTest(role=role):
                self.client.logout()
                response = self.signup(f"new_{role.value}", role.value)
                self.assertRedirects(response, reverse("home"))
                user = CustomUser.objects.get(username=f"new_{role.value}")
                self.assertEqual(user.role, role.value)
                self.assertEqual(
                    list(user.groups.values_list("name", flat=True)),
                    [role.label])

    def test_signup_never_grants_admin_access(self):
        for role in (Role.EDITOR, Role.PUBLISHER):
            with self.subTest(role=role):
                self.client.logout()
                self.signup(f"admin_try_{role.value}", role.value)
                user = CustomUser.objects.get(
                    username=f"admin_try_{role.value}")
                self.assertFalse(user.is_staff)
                self.assertFalse(user.is_superuser)
                # Logged in after sign-up, but the admin still refuses.
                response = self.client.get(reverse("admin:index"))
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("admin:login"), response.url)

    def test_signup_ignores_injected_staff_flag(self):
        self.client.post(reverse("signup"), {
            "username": "sneaky", "email": "s@example.com",
            "role": Role.EDITOR, "password1": "Str0ng-pass-123",
            "password2": "Str0ng-pass-123", "is_staff": "on",
            "is_superuser": "on",
        })
        user = CustomUser.objects.get(username="sneaky")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_signup_rejects_unknown_role(self):
        response = self.signup("odd", "admin")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CustomUser.objects.filter(username="odd").exists())


class EditorViewTests(NewsTestCase):
    def test_review_queue_only_lists_editors_articles(self):
        self.make_article("Weekly draft", self.other_journalist,
                          self.weekly)
        self.make_article("Indie draft", self.other_journalist)
        self.client.force_login(self.editor)
        response = self.client.get(reverse("pending_articles"))
        self.assertContains(response, "Draft")
        self.assertContains(response, "Indie draft")
        self.assertNotContains(response, "Weekly draft")

    def test_editor_cannot_approve_other_publication_via_web(self):
        weekly_draft = self.make_article(
            "Weekly draft", self.other_journalist, self.weekly)
        self.client.force_login(self.editor)
        response = self.client.post(
            reverse("approve_article", args=[weekly_draft.pk]))
        self.assertEqual(response.status_code, 403)
        weekly_draft.refresh_from_db()
        self.assertFalse(weekly_draft.approved)


class PublisherViewTests(NewsTestCase):
    def test_publisher_can_create_publication(self):
        self.client.force_login(self.publisher_user)
        response = self.client.post(reverse("publisher_create"), {
            "name": "The Evening", "description": "Evening news",
            "editors": [self.editor.pk],
            "journalists": [self.journalist.pk],
        })
        publication = Publisher.objects.get(name="The Evening")
        self.assertRedirects(response, publication.get_absolute_url())
        self.assertEqual(publication.owner, self.publisher_user)
        self.assertEqual(list(publication.journalists.all()),
                         [self.journalist])

    def test_other_roles_cannot_create_publication(self):
        for user in (self.reader, self.editor, self.journalist):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(reverse("publisher_create"))
                self.assertEqual(response.status_code, 403)

    def test_owner_can_assign_staff(self):
        self.client.force_login(self.publisher_user)
        self.client.post(
            reverse("publisher_manage", args=[self.daily.pk]), {
                "name": "The Daily", "description": "",
                "editors": [], "journalists": [self.journalist.pk,
                                               self.other_journalist.pk],
            })
        self.assertFalse(self.daily.editors.exists())
        self.assertEqual(self.daily.journalists.count(), 2)

    def test_manage_form_rejects_wrong_role_as_editor(self):
        self.client.force_login(self.publisher_user)
        response = self.client.post(
            reverse("publisher_manage", args=[self.daily.pk]), {
                "name": "The Daily", "editors": [self.reader.pk],
            })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.daily.editors.filter(pk=self.editor.pk)
                        .exists())

    def test_non_owner_cannot_manage(self):
        self.client.force_login(self.other_publisher_user)
        response = self.client.get(
            reverse("publisher_manage", args=[self.daily.pk]))
        self.assertEqual(response.status_code, 403)

    def test_assigned_editor_gains_review_rights(self):
        weekly_draft = self.make_article(
            "Weekly draft", self.other_journalist, self.weekly)
        self.weekly.owner = self.other_publisher_user
        self.weekly.save()
        self.client.force_login(self.other_publisher_user)
        self.client.post(
            reverse("publisher_manage", args=[self.weekly.pk]), {
                "name": "The Weekly", "editors": [self.editor.pk],
                "journalists": [self.other_journalist.pk],
            })
        self.client.force_login(self.editor)
        response = self.client.post(
            reverse("approve_article", args=[weekly_draft.pk]))
        self.assertEqual(response.status_code, 302)
        weekly_draft.refresh_from_db()
        self.assertTrue(weekly_draft.approved)

    def test_owner_sees_pending_articles(self):
        self.client.force_login(self.publisher_user)
        response = self.client.get(
            reverse("publisher_detail", args=[self.daily.pk]))
        self.assertContains(response, "Awaiting editor review")
        self.assertContains(response, "Draft")
