"""Forms used by the website."""

from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Article, CustomUser, Newsletter, Publisher, Role


class SignUpForm(UserCreationForm):
    """Registration form for every application role.

    The chosen role decides the user's group and permissions. It never
    grants access to the Django admin: that stays limited to staff and
    superusers created by an administrator.
    """

    email = forms.EmailField(
        required=True,
        help_text="Readers receive approved articles at this address.",
    )
    role = forms.ChoiceField(
        choices=Role.choices,
        initial=Role.READER,
        widget=forms.RadioSelect,
        help_text=(
            "Reader: read and subscribe. Journalist: write articles and "
            "newsletters. Editor: review and approve articles. Publisher: "
            "run publications and choose their editors and journalists."
        ),
    )

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ("username", "email", "role")

    def save(self, commit=True):
        user = super().save(commit=False)
        # Application roles are never admin roles.
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
        return user


class PublisherForm(forms.ModelForm):
    """Lets a publisher run a publication and choose its staff."""

    class Meta:
        model = Publisher
        fields = ("name", "description", "editors", "journalists")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "editors": forms.CheckboxSelectMultiple,
            "journalists": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["editors"].queryset = CustomUser.objects.filter(
            role=Role.EDITOR).order_by("username")
        self.fields["journalists"].queryset = CustomUser.objects.filter(
            role=Role.JOURNALIST).order_by("username")


class ArticleForm(forms.ModelForm):
    """Article form. A journalist can only pick publishers they write for;
    leaving it empty publishes the article independently."""

    class Meta:
        model = Article
        fields = ("title", "content", "publisher")
        widgets = {"content": forms.Textarea(attrs={"rows": 12})}

    def __init__(self, *args, author=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["publisher"].required = False
        self.fields["publisher"].empty_label = "Independent (no publisher)"
        if author is not None:
            self.fields["publisher"].queryset = author.writing_publishers.all()
            self.instance.author = author


class NewsletterForm(forms.ModelForm):
    """Newsletter form with a checklist for curating its articles.

    Only approved articles can be curated, so readers never see a draft
    through a newsletter.
    """

    class Meta:
        model = Newsletter
        fields = ("title", "description", "articles")
        labels = {"articles": "Articles in this newsletter"}
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "articles": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        articles = self.fields["articles"]
        articles.queryset = Article.objects.filter(
            approved=True).select_related("author", "publisher")
        articles.label_from_instance = self.article_label
        if articles.queryset.exists():
            articles.help_text = (
                "Tick the approved articles to include. You can change "
                "the selection at any time.")
        else:
            articles.help_text = (
                "There are no approved articles yet. Save the newsletter "
                "now and add articles once an editor approves some.")

    @staticmethod
    def article_label(article):
        source = article.publisher.name if article.publisher else "Independent"
        author = article.author.username if article.author else "Unknown"
        return f"{article.title} ({author}, {source})"


class AddToNewsletterForm(forms.Form):
    """Adds one article to a newsletter the user is allowed to edit."""

    newsletter = forms.ModelChoiceField(
        queryset=Newsletter.objects.none(), empty_label=None)

    def __init__(self, *args, newsletters=None, **kwargs):
        super().__init__(*args, **kwargs)
        if newsletters is not None:
            self.fields["newsletter"].queryset = newsletters
