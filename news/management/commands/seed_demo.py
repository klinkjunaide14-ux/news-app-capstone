"""Create demo users, publishers, articles and a newsletter.

Usage: python manage.py seed_demo
All demo accounts use the password given by --password.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from news.models import Article, CustomUser, Newsletter, Publisher, Role

DEMO_USERS = [
    ("reader", Role.READER),
    ("editor", Role.EDITOR),
    ("journalist", Role.JOURNALIST),
    ("freelancer", Role.JOURNALIST),
    ("publisher", Role.PUBLISHER),
]


class Command(BaseCommand):
    help = "Create demo data for trying the news app."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="demo-pass-123",
                            help="Password for every demo account.")

    @transaction.atomic
    def handle(self, *args, **options):
        users = {}
        for username, role in DEMO_USERS:
            user, created = CustomUser.objects.get_or_create(
                username=username,
                defaults={"role": role, "email": f"{username}@example.com"},
            )
            if created:
                user.set_password(options["password"])
                user.save()
            users[username] = user

        publisher, _ = Publisher.objects.get_or_create(
            name="The Daily Ledger",
            defaults={"description": "City news, every morning."},
        )
        publisher.owner = users["publisher"]
        publisher.save()
        publisher.editors.add(users["editor"])
        publisher.journalists.add(users["journalist"])

        articles = [
            ("Council approves new cycle lanes", users["journalist"],
             publisher, True),
            ("Inside the night market revival", users["freelancer"],
             None, True),
            ("Budget talks stall again", users["journalist"],
             publisher, False),
        ]
        for title, author, pub, approved in articles:
            Article.objects.get_or_create(
                title=title,
                defaults={
                    "content": f"{title}. Full story text goes here.",
                    "author": author,
                    "publisher": pub,
                    "approved": approved,
                    "approved_by": users["editor"] if approved else None,
                },
            )

        newsletter, _ = Newsletter.objects.get_or_create(
            title="Weekend briefing",
            defaults={"description": "The week's best reads.",
                      "author": users["journalist"]},
        )
        newsletter.articles.set(Article.objects.filter(approved=True))
        users["reader"].subscribed_publishers.add(publisher)

        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Accounts: reader, editor, journalist, "
            "freelancer, publisher."))
