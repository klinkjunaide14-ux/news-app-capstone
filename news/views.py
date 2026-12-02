"""Website views (HTML pages)."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import access
from .forms import (AddToNewsletterForm, ArticleForm, NewsletterForm,
                    PublisherForm, SignUpForm)
from .models import Article, CustomUser, Newsletter, Publisher, Role


def role_required(*roles):
    """Allow a view only for logged-in users with one of ``roles``."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


# --------------------------------------------------------------------------
# Accounts
# --------------------------------------------------------------------------
def signup(request):
    """Register a new reader account and log the user in."""
    if request.user.is_authenticated:
        return redirect("home")
    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Welcome, {user.username}!")
        return redirect("home")
    return render(request, "registration/signup.html", {"form": form})


# --------------------------------------------------------------------------
# Articles
# --------------------------------------------------------------------------
def home(request):
    """Front page: all approved articles."""
    articles = Article.objects.filter(approved=True).select_related(
        "author", "publisher"
    )
    return render(request, "news/home.html", {"articles": articles})


def article_detail(request, pk):
    """Show one article if the current user may view it."""
    article = get_object_or_404(access.visible_articles(request.user), pk=pk)
    context = {
        "article": article,
        "can_edit": access.can_edit_article(request.user, article),
        "can_approve": not article.approved
        and access.can_review_article(request.user, article),
        "newsletters": article.newsletters.all(),
    }
    if article.approved:
        # Newsletters this user may add the article to.
        choices = access.editable_newsletters(request.user).exclude(
            articles=article)
        if choices.exists():
            context["add_form"] = AddToNewsletterForm(newsletters=choices)
    return render(request, "news/article_detail.html", context)


@require_POST
@role_required(Role.JOURNALIST, Role.EDITOR)
def add_article_to_newsletter(request, pk):
    """Add an approved article to a newsletter the user can edit."""
    article = get_object_or_404(Article, pk=pk, approved=True)
    form = AddToNewsletterForm(
        request.POST,
        newsletters=access.editable_newsletters(request.user))
    if not form.is_valid():
        raise PermissionDenied
    newsletter = form.cleaned_data["newsletter"]
    newsletter.articles.add(article)
    messages.success(request, f"Added to \"{newsletter.title}\".")
    return redirect(article)


@require_POST
@login_required
def remove_article_from_newsletter(request, pk, article_pk):
    """Take an article out of a newsletter."""
    newsletter = get_object_or_404(Newsletter, pk=pk)
    if not access.can_edit_newsletter(request.user, newsletter):
        raise PermissionDenied
    article = get_object_or_404(Article, pk=article_pk)
    newsletter.articles.remove(article)
    messages.info(request, f"Removed \"{article.title}\".")
    return redirect(newsletter)


@role_required(Role.JOURNALIST)
def article_create(request):
    """Let a journalist write an article for editor review."""
    form = ArticleForm(request.POST or None, author=request.user)
    if request.method == "POST" and form.is_valid():
        article = form.save()
        messages.success(request, "Article submitted for editor review.")
        return redirect(article)
    return render(request, "news/form.html",
                  {"form": form, "title": "Write an article"})


@login_required
def article_update(request, pk):
    """Edit an article; allowed for its author or an editor."""
    article = get_object_or_404(Article, pk=pk)
    if not access.can_edit_article(request.user, article):
        raise PermissionDenied
    # Editors keep the original author; journalists edit their own work.
    form = ArticleForm(request.POST or None, instance=article,
                       author=article.author)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Article updated.")
        return redirect(article)
    return render(request, "news/form.html",
                  {"form": form, "title": f"Edit: {article.title}"})


@login_required
def article_delete(request, pk):
    """Confirm and delete an article the user may edit."""
    article = get_object_or_404(Article, pk=pk)
    if not access.can_edit_article(request.user, article):
        raise PermissionDenied
    if request.method == "POST":
        article.delete()
        messages.success(request, "Article deleted.")
        return redirect("home")
    return render(request, "news/confirm_delete.html", {"object": article})


@role_required(Role.JOURNALIST)
def my_articles(request):
    """List the logged-in journalist's own articles."""
    articles = request.user.articles.select_related("publisher")
    return render(request, "news/my_articles.html", {"articles": articles})


# --------------------------------------------------------------------------
# Editor review
# --------------------------------------------------------------------------
@role_required(Role.EDITOR)
def pending_articles(request):
    """Unapproved articles this editor is responsible for."""
    articles = access.reviewable_articles(request.user).filter(
        approved=False)
    return render(request, "news/pending.html", {"articles": articles})


@require_POST
@role_required(Role.EDITOR)
def approve_article(request, pk):
    """Approve an article. The post_save signal then emails subscribers
    and logs the article to /api/approved/."""
    article = get_object_or_404(Article, pk=pk)
    if not access.can_review_article(request.user, article):
        raise PermissionDenied
    if article.approved:
        messages.info(request, "That article is already approved.")
    else:
        article.approved = True
        article.approved_by = request.user
        article.save()
        messages.success(request, f"Approved \"{article.title}\".")
    return redirect("pending_articles")


# --------------------------------------------------------------------------
# Newsletters
# --------------------------------------------------------------------------
def newsletter_list(request):
    """List newsletters visible to the current user."""
    editable = set(access.editable_newsletters(request.user)
                   .values_list("pk", flat=True))
    context = {
        "newsletters": access.newsletter_queryset(),
        "editable_ids": editable,
        "can_create": access.can_create_newsletter(request.user),
    }
    return render(request, "news/newsletter_list.html", context)


def newsletter_detail(request, pk):
    """Show a newsletter and the articles it contains."""
    newsletter = get_object_or_404(access.newsletter_queryset(), pk=pk)
    context = {
        "newsletter": newsletter,
        "articles": newsletter.articles.filter(approved=True),
        "can_edit": access.can_edit_newsletter(request.user, newsletter),
    }
    return render(request, "news/newsletter_detail.html", context)


@role_required(Role.JOURNALIST, Role.EDITOR)
def newsletter_create(request):
    form = NewsletterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        newsletter = form.save(commit=False)
        newsletter.author = request.user
        newsletter.save()
        form.save_m2m()
        messages.success(request, "Newsletter created.")
        return redirect(newsletter)
    return render(request, "news/form.html",
                  {"form": form, "title": "Create a newsletter"})


@login_required
def newsletter_update(request, pk):
    newsletter = get_object_or_404(access.newsletter_queryset(), pk=pk)
    if not access.can_edit_newsletter(request.user, newsletter):
        raise PermissionDenied
    form = NewsletterForm(request.POST or None, instance=newsletter)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Newsletter updated.")
        return redirect(newsletter)
    return render(request, "news/form.html",
                  {"form": form, "title": f"Edit: {newsletter.title}"})


@login_required
def newsletter_delete(request, pk):
    newsletter = get_object_or_404(access.newsletter_queryset(), pk=pk)
    if not access.can_edit_newsletter(request.user, newsletter):
        raise PermissionDenied
    if request.method == "POST":
        newsletter.delete()
        messages.success(request, "Newsletter deleted.")
        return redirect("newsletter_list")
    return render(request, "news/confirm_delete.html", {"object": newsletter})


# --------------------------------------------------------------------------
# Publishers, journalists and subscriptions
# --------------------------------------------------------------------------
def publisher_list(request):
    """List all publishers."""
    return render(request, "news/publisher_list.html",
                  {"publishers": Publisher.objects.all()})


def publisher_detail(request, pk):
    """Show a publisher with its staff and approved articles."""
    publisher = get_object_or_404(Publisher, pk=pk)
    user = request.user
    can_manage = access.can_manage_publisher(user, publisher)
    context = {
        "publisher": publisher,
        "articles": publisher.articles.filter(approved=True),
        "is_subscribed": user.is_authenticated and user.is_reader
        and user.subscribed_publishers.filter(pk=pk).exists(),
        "can_manage": can_manage,
        # The owner can follow drafts through review.
        "pending": publisher.articles.filter(approved=False)
        if can_manage else None,
    }
    return render(request, "news/publisher_detail.html", context)


@role_required(Role.PUBLISHER)
def my_publications(request):
    publications = request.user.owned_publishers.prefetch_related(
        "editors", "journalists")
    return render(request, "news/my_publications.html",
                  {"publications": publications})


@role_required(Role.PUBLISHER)
def publisher_create(request):
    form = PublisherForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        publisher = form.save(commit=False)
        publisher.owner = request.user
        publisher.save()
        form.save_m2m()
        messages.success(request, f"Created {publisher.name}.")
        return redirect(publisher)
    return render(request, "news/form.html",
                  {"form": form, "title": "Create a publication"})


@role_required(Role.PUBLISHER)
def publisher_manage(request, pk):
    """Edit a publication and choose its editors and journalists."""
    publisher = get_object_or_404(Publisher, pk=pk)
    if not access.can_manage_publisher(request.user, publisher):
        raise PermissionDenied
    form = PublisherForm(request.POST or None, instance=publisher)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Updated {publisher.name}.")
        return redirect(publisher)
    return render(request, "news/form.html",
                  {"form": form, "title": f"Manage {publisher.name}"})


def journalist_detail(request, pk):
    """Show a journalist's profile and approved articles."""
    journalist = get_object_or_404(CustomUser, pk=pk, role=Role.JOURNALIST)
    user = request.user
    context = {
        "journalist": journalist,
        "articles": journalist.articles.filter(approved=True),
        "newsletters": journalist.newsletters.all(),
        "is_subscribed": user.is_authenticated and user.is_reader
        and user.subscribed_journalists.filter(pk=pk).exists(),
    }
    return render(request, "news/journalist_detail.html", context)


@require_POST
@role_required(Role.READER)
def toggle_publisher_subscription(request, pk):
    publisher = get_object_or_404(Publisher, pk=pk)
    subscriptions = request.user.subscribed_publishers
    if subscriptions.filter(pk=pk).exists():
        subscriptions.remove(publisher)
        messages.info(request, f"Unsubscribed from {publisher.name}.")
    else:
        subscriptions.add(publisher)
        messages.success(request, f"Subscribed to {publisher.name}.")
    return redirect(publisher)


@require_POST
@role_required(Role.READER)
def toggle_journalist_subscription(request, pk):
    journalist = get_object_or_404(CustomUser, pk=pk, role=Role.JOURNALIST)
    subscriptions = request.user.subscribed_journalists
    if subscriptions.filter(pk=pk).exists():
        subscriptions.remove(journalist)
        messages.info(request, f"Unsubscribed from {journalist.username}.")
    else:
        subscriptions.add(journalist)
        messages.success(request, f"Subscribed to {journalist.username}.")
    return redirect("journalist_detail", pk=pk)


@role_required(Role.READER)
def my_feed(request):
    """Approved articles from the reader's subscriptions."""
    return render(request, "news/feed.html",
                  {"articles": access.subscribed_articles(request.user)})
