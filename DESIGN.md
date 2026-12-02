# Design: News Application

## 1. Functional requirements

| # | Requirement |
| --- | --- |
| F1 | Users register, log in and log out. At registration each user picks one role: Reader, Journalist, Editor or Publisher. |
| F2 | Each user is automatically added to the group for their role, and the group grants that role's permissions. |
| F3 | Readers can view approved articles and newsletters, and nothing more. |
| F4 | Readers can subscribe to and unsubscribe from publishers and journalists, and see a feed of their subscriptions. |
| F5 | Journalists can create, view, update and delete their own articles and newsletters. |
| F6 | An article is either independent (journalist only) or belongs to a publisher the journalist writes for. |
| F7 | New articles start unapproved and are hidden from readers. |
| F8 | Editors review, approve, update and delete articles that are independent or belong to a publication they edit for, from a review queue. They can create newsletters and update or delete any newsletter, including its articles. |
| F9 | When an article is approved, subscribers of its journalist or publisher are emailed. |
| F10 | When an article is approved, it is POSTed to the app's own `/api/approved/` endpoint and logged. |
| F11 | A REST API offers the article endpoints the brief lists, plus newsletters and publishers, with token authentication. |
| F12 | The API restricts actions by role: only journalists create, only editors approve, readers only view. |
| F13 | A newsletter is a curated set of approved articles with a title, description, author and creation date. Articles are assigned on the newsletter form (a checklist) or from an article's page ("Add to newsletter"), and can be removed from the newsletter page. |
| F14 | Publishers create publications, edit their own publications and choose which editors and journalists work for each one. They can follow their publications' drafts through review. |
| F15 | Registering with any role never grants access to the Django admin; only staff and superusers created by an administrator can open it. |

## 2. Non-functional requirements

| Area | Requirement |
| --- | --- |
| Security | Every view and endpoint checks role and ownership on the server. API uses token authentication. Registration never sets `is_staff` or `is_superuser`, so application roles are kept apart from Django admin access. CSRF protection on all forms. Secrets come from environment variables. |
| Reliability | A failed email or `/api/approved/` call is logged and never rolls back an approval. |
| Maintainability | PEP 8, docstrings, modular files (models, access rules, services, signals, views, API). The access rules live in one module that both the website and the API use. |
| Testability | 120 automated Django/DRF tests. Network and email calls are mocked. |
| Performance | `select_related` and `prefetch_related` avoid N+1 queries on list pages and endpoints. |
| Portability | MariaDB in normal use, SQLite for quick local runs. Pure-Python MariaDB driver (PyMySQL). |
| Usability | Clean, responsive layout. Navigation shows only the actions the user's role allows. Feedback messages after every action. |

## 3. Database design (3NF)

```
CustomUser (id PK, username, email, password, role, ...)
Publisher  (id PK, name UNIQUE, description, owner_id FK→CustomUser NULL, created_at)
Article    (id PK, title, content, author_id FK→CustomUser NULL,
            publisher_id FK→Publisher NULL, approved, approved_by_id FK→CustomUser NULL,
            created_at, updated_at)
Newsletter (id PK, title, description, author_id FK→CustomUser NULL, created_at)
ApprovedArticleLog (id PK, article_id FK→Article NULL, title, author_username,
                    publisher_name, received_at)

Join tables (many-to-many):
  Publisher_editors        (publisher_id, customuser_id)
  Publisher_journalists    (publisher_id, customuser_id)
  User_subscribed_publishers  (customuser_id, publisher_id)
  User_subscribed_journalists (from_customuser_id, to_customuser_id)
  Newsletter_articles      (newsletter_id, article_id)
  User_groups / Group_permissions (Django auth)
```

Normalisation notes:

* **1NF**: every column holds one value. Multi-valued facts (a publisher's
  editors, a reader's subscriptions, a newsletter's articles) are join tables,
  not lists in a column.
* **2NF**: every table has a single-column surrogate key, so there are no
  partial dependencies.
* **3NF**: no non-key column depends on another non-key column. An article
  stores `publisher_id` and `author_id` rather than copying publisher or author
  names. `ApprovedArticleLog` deliberately stores a snapshot of the title,
  author and publisher, because it records what was shared at that moment and
  must stay correct if the article is later edited or deleted.
* **Role-specific fields**: reader subscriptions and journalist content are
  relations, not nullable columns. The model clears them when the role does
  not match.

### Relationships

* A publisher has many editors and many journalists (M:N), and many articles (1:N).
* A journalist writes many articles and newsletters (1:N).
* A reader subscribes to many publishers and many journalists (M:N).
* A newsletter contains many articles, and an article can appear in many newsletters (M:N).

## 4. Roles and permissions

| Group | Article | Newsletter | Extra |
| --- | --- | --- | --- |
| Reader | view | view | subscribe to publishers and journalists |
| Editor | view, change, delete (independent articles and publications they edit for) | add, view, change, delete (any newsletter, including its articles) | `approve_article` (same scope) |
| Journalist | add, view, change, delete (own) | add, view, change, delete (own) | |
| Publisher | view | view | add, view, change, delete publications (own); choose their editors and journalists |

Group permissions are the baseline. Ownership ("own") is checked on top of
them in `news/access.py`.

## 5. Approval sequence

```
Editor clicks "Approve" (website) or POST /api/articles/<id>/approve/
  └─ article.approved = True; article.save()
       ├─ pre_save:  remember previous approved value (False)
       └─ post_save: approved changed False → True
             ├─ email every reader subscribed to the journalist or publisher
             └─ requests.post(/api/approved/, X-Internal-Key) → ApprovedArticleLog row
```

Saving an article that was already approved does not send anything again.

## 6. UI/UX plan

| Page | URL | Audience |
| --- | --- | --- |
| Latest articles | `/` | everyone |
| Article page (approve / edit / delete buttons when allowed) | `/articles/<id>/` | everyone; drafts for author and editors |
| Write article | `/articles/new/` | journalists |
| My articles | `/articles/mine/` | journalists |
| Review queue | `/articles/pending/` | editors |
| Newsletters list and detail, create, edit and choose articles, remove an article | `/newsletters/...` | view: everyone; create: journalists and editors; edit: owning journalist and editors |
| Add an article to a newsletter | `/articles/<id>/add-to-newsletter/` (form on the article page) | journalists (own newsletters) and editors |
| Publishers list and detail with subscribe button | `/publishers/...` | everyone; subscribe: readers |
| My publications, create and manage a publication | `/publishers/mine/`, `/publishers/new/`, `/publishers/<id>/manage/` | publishers (manage: owner only) |
| Journalist profile with subscribe button | `/journalists/<id>/` | everyone; subscribe: readers |
| My feed | `/feed/` | readers |
| Sign up, log in | `/signup/`, `/accounts/login/` | visitors |

Principles: a single readable column, serif headlines for a newspaper feel,
role-aware navigation, clear Pending and Approved badges, a confirmation page
before deleting, and a message after every action.
