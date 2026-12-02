"""Website URL routes for the news app."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path("feed/", views.my_feed, name="my_feed"),

    path("articles/new/", views.article_create, name="article_create"),
    path("articles/mine/", views.my_articles, name="my_articles"),
    path("articles/pending/", views.pending_articles,
         name="pending_articles"),
    path("articles/<int:pk>/", views.article_detail, name="article_detail"),
    path("articles/<int:pk>/edit/", views.article_update,
         name="article_update"),
    path("articles/<int:pk>/delete/", views.article_delete,
         name="article_delete"),
    path("articles/<int:pk>/approve/", views.approve_article,
         name="approve_article"),
    path("articles/<int:pk>/add-to-newsletter/",
         views.add_article_to_newsletter,
         name="add_article_to_newsletter"),

    path("newsletters/", views.newsletter_list, name="newsletter_list"),
    path("newsletters/new/", views.newsletter_create,
         name="newsletter_create"),
    path("newsletters/<int:pk>/", views.newsletter_detail,
         name="newsletter_detail"),
    path("newsletters/<int:pk>/edit/", views.newsletter_update,
         name="newsletter_update"),
    path("newsletters/<int:pk>/delete/", views.newsletter_delete,
         name="newsletter_delete"),
    path("newsletters/<int:pk>/remove/<int:article_pk>/",
         views.remove_article_from_newsletter,
         name="remove_article_from_newsletter"),

    path("publishers/", views.publisher_list, name="publisher_list"),
    path("publishers/new/", views.publisher_create,
         name="publisher_create"),
    path("publishers/mine/", views.my_publications,
         name="my_publications"),
    path("publishers/<int:pk>/manage/", views.publisher_manage,
         name="publisher_manage"),
    path("publishers/<int:pk>/", views.publisher_detail,
         name="publisher_detail"),
    path("publishers/<int:pk>/subscribe/",
         views.toggle_publisher_subscription,
         name="toggle_publisher_subscription"),
    path("journalists/<int:pk>/", views.journalist_detail,
         name="journalist_detail"),
    path("journalists/<int:pk>/subscribe/",
         views.toggle_journalist_subscription,
         name="toggle_journalist_subscription"),
]
