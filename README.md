# The Daily Desk: News Application (Django capstone)

A news platform where independent journalists and publisher journalists write
articles, editors review and approve them, and readers subscribe to the
publishers and journalists they want to follow. When an article is approved it
is emailed to subscribers and logged through the app's own REST endpoint
(`/api/approved/`).

## Features

* **Four roles, all available at sign-up**: Reader, Journalist, Editor and
  Publisher. Each user is placed in the matching Django group automatically,
  and the group carries that role's permissions. These are application roles
  only: none of them makes a user staff, so none of them can open `/admin/`.
* **Website**: browse articles, newsletters and publishers; readers subscribe
  and get a personal feed; journalists write articles and newsletters; editors
  have a review queue to approve, edit or delete articles; publishers create
  publications and choose the editors and journalists who work for them.
* **Role-based access control on the server**: every view and API endpoint
  checks the user's role (and ownership) in `news/access.py`, so hiding a
  button is never the only protection.
* **Approval workflow (Option 1: Django signals)**: `pre_save` and `post_save`
  signals detect when `approved` changes from False to True. The handler then
  emails subscribers and POSTs the article to `/api/approved/` with
  `requests`.
* **REST API** built with Django REST Framework, using token authentication
  and role-based permissions.
* **120 automated tests** covering the API, roles, subscriptions, newsletters,
  the approval signal (with mocking) and the website views.
* **MariaDB** is the default database, with an SQLite fallback for quick runs.

## Project layout

```
news_app/
├── manage.py
├── requirements.txt
├── DESIGN.md                 requirements, database design, UI plan
├── news_project/             settings and root URLs
└── news/
    ├── models.py             CustomUser, Publisher, Article, Newsletter, ApprovedArticleLog
    ├── roles.py              role → permission mapping, group setup
    ├── signals.py            approval signal + group creation after migrate
    ├── services.py           email subscribers, POST to /api/approved/
    ├── access.py             access rules shared by website and API
    ├── views.py / urls.py    website
    ├── api_views.py / api_urls.py / serializers.py / permissions.py   REST API
    ├── management/commands/seed_demo.py
    ├── templates/ static/
    └── tests/                test_api.py, test_approval.py, test_models_and_views.py
```

## Run with venv

Requires Python 3.8+.

```powershell
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

### Database: MariaDB (default)

Create the database and a user in MariaDB:

```sql
CREATE DATABASE news_app CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'news_user'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON news_app.* TO 'news_user'@'localhost';
-- the test runner creates test_news_app, so allow that too:
GRANT ALL PRIVILEGES ON test_news_app.* TO 'news_user'@'localhost';
FLUSH PRIVILEGES;
```

Then set the connection details as environment variables (PowerShell):

```powershell
$env:DB_NAME = "news_app"
$env:DB_USER = "news_user"
$env:DB_PASSWORD = "choose-a-password"
$env:DB_HOST = "127.0.0.1"
$env:DB_PORT = "3306"
```

PyMySQL is used as the driver, so no C compiler is needed on Windows. If you
have `mysqlclient` installed instead, Django will use that.

### Database: SQLite (quick start)

```powershell
$env:USE_SQLITE = "1"
```

### Run

```powershell
python manage.py migrate
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver
```

`migrate` creates the Reader, Journalist, Editor and Publisher groups with
their permissions. `seed_demo` adds demo accounts (`reader`, `editor`,
`journalist`, `freelancer`, `publisher`, password `demo-pass-123`), a
publication owned by `publisher`, articles and a newsletter.

### Curating newsletters

Journalists and editors can assign approved articles to a newsletter in two
ways:

* On the newsletter's **Create** or **Edit and choose articles** form, tick
  the articles to include.
* On any approved article's page, use **Add to newsletter** and pick one of
  the newsletters you can edit.

The newsletter page lists its curated articles, and anyone who can edit the
newsletter can remove an article from it there. Only approved articles can
be added, so readers never see a draft through a newsletter.

### Roles and the editorial workflow

| Role | Can do |
| --- | --- |
| Reader | View approved articles and newsletters; subscribe to publications and journalists; personal feed |
| Journalist | Create, view, update and delete their own articles and newsletters; write for publications they've been added to, or independently |
| Editor | Review queue; approve, update and delete independent articles and articles of publications they edit for; create newsletters, and update and delete any newsletter, including which articles it contains |
| Publisher | Create publications; edit their own publications and choose their editors and journalists; follow their publications' drafts through review |

The workflow: a **publisher** creates a publication and adds editors and
journalists → a **journalist** submits an article for that publication → one
of the publication's **editors** approves it → subscribed **readers** are
emailed and the article is logged at `/api/approved/`. Independent articles
(no publication) can be approved by any editor.

Every role can be chosen at sign-up (`/signup/`). Registering never sets
`is_staff` or `is_superuser`, so the Django admin stays limited to
administrators created with `python manage.py createsuperuser`.

Emails are printed to the console by default. To send real email, set
`EMAIL_BACKEND` to `django.core.mail.backends.smtp.EmailBackend` and configure
Django's standard SMTP settings.

### Run the tests

```powershell
python manage.py test news
```

## Run with Docker

Requires [Docker](https://docs.docker.com/get-docker/). The image uses
SQLite, so no database server is needed.

```bash
docker build -t news-app .
docker run -p 8000:8000 news-app
```

Open <http://127.0.0.1:8000/>. Migrations run automatically when the
container starts. To add demo data or an admin account, run these in a
second terminal while the container is running:

```bash
docker ps                                    # find the container ID
docker exec -it <container-id> python manage.py seed_demo
docker exec -it <container-id> python manage.py createsuperuser
```

Pass secrets and settings with `-e`, for example:

```bash
docker run -p 8000:8000 -e DJANGO_SECRET_KEY=<your-key> -e DJANGO_DEBUG=0 news-app
```

## Documentation

Sphinx documentation lives in `docs/`. Open `docs/build/html/index.html`
in a browser to read it. To rebuild it after changing docstrings:

```bash
pip install -r docs/requirements.txt
python -m sphinx -b html docs/source docs/build/html
```

## Secrets

No passwords or keys are committed to this repository. Before deploying,
supply your own values through environment variables (see the table
below):

* **`DJANGO_SECRET_KEY`**: generate one with
  `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`.
* **`DB_PASSWORD`**: the password you chose when creating the MariaDB user
  (not needed when `USE_SQLITE=1` or when using Docker).
* **`APPROVED_ARTICLE_API_KEY`**: any long random string; it only needs to
  be the same value on the server that sends and receives approvals.

You can keep these in a local `.env` file; it is listed in `.gitignore` so
it is never committed.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `USE_SQLITE` | unset | `1` uses SQLite instead of MariaDB |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | `news_app`, `news_user`, empty, `127.0.0.1`, `3306` | MariaDB connection |
| `DJANGO_SECRET_KEY` | development key | Set a real key in production |
| `DJANGO_DEBUG` | `1` | `0` turns debug off |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost,testserver` | Comma-separated hosts |
| `APPROVED_ARTICLE_ENDPOINT` | `http://127.0.0.1:8000/api/approved/` | Where the approval signal POSTs; change it if you run on another port |
| `APPROVED_ARTICLE_API_KEY` | development key | Shared secret the signal sends to `/api/approved/` |
| `EMAIL_BACKEND` | console backend | Django email backend |

## REST API

Get a token, then send it in the `Authorization` header:

```
POST /api/token/        {"username": "...", "password": "..."}  →  {"token": "..."}
Authorization: Token <token>
```

| Method | Endpoint | Who | Description |
| --- | --- | --- | --- |
| GET | `/api/articles/` | any role | All approved articles |
| GET | `/api/articles/subscribed/` | reader | Approved articles from the reader's subscriptions |
| GET | `/api/articles/<id>/` | any role | One article (drafts only for their author and editors) |
| POST | `/api/articles/` | journalist | Create an article (starts unapproved) |
| PUT/PATCH | `/api/articles/<id>/` | editor, owning journalist | Update |
| DELETE | `/api/articles/<id>/` | editor, owning journalist | Delete |
| GET | `/api/articles/pending/` | editor | Articles awaiting approval |
| POST | `/api/articles/<id>/approve/` | editor | Approve (triggers email + log) |
| GET/POST | `/api/newsletters/` | view: any role; create: journalist, editor | Newsletters (`articles` is a list of approved article ids) |
| GET/PUT/PATCH/DELETE | `/api/newsletters/<id>/` | edit: editor, owning journalist | One newsletter |
| GET | `/api/publishers/`, `/api/publishers/<id>/` | any role | Publications |
| POST | `/api/publishers/` | publisher | Create a publication (`name`, `description`, `editor_ids`, `journalist_ids`) |
| PUT/PATCH/DELETE | `/api/publishers/<id>/` | owning publisher | Manage a publication and its staff |
| POST | `/api/approved/` | internal (`X-Internal-Key` header) | Log an approved article |
| GET | `/api/approved/` | editor | View the approval log |

Example with curl:

```bash
curl -X POST http://127.0.0.1:8000/api/token/ -d "username=journalist&password=demo-pass-123"
curl -H "Authorization: Token <token>" -d "title=Hello&content=World" http://127.0.0.1:8000/api/articles/
```

## Design decisions

* **Signals (Option 1)** were chosen so the approval side effects run the same
  way however an article is approved: from the website, the API or the admin.
* **"None" for fields of other roles**: many-to-many fields can't hold `None`,
  so `CustomUser.save()` clears the subscription fields of non-readers and
  detaches independent content from non-journalists. It also moves the user to
  the group that matches their role.
* **One place for access rules** (`news/access.py`) keeps the website and the
  API consistent.
* **A failed `/api/approved/` call never blocks an approval.** It is logged as
  a warning and the article stays approved.

See [DESIGN.md](DESIGN.md) for the requirements, the normalised database
design and the UI plan.
