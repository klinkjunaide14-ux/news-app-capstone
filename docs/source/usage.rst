Getting started
===============

Run with a virtual environment::

    python -m venv venv
    venv\Scripts\activate        # Windows
    source venv/bin/activate     # macOS / Linux
    pip install -r requirements.txt
    set USE_SQLITE=1             # Windows (use export on macOS / Linux)
    python manage.py migrate
    python manage.py runserver

Run with Docker::

    docker build -t news-app .
    docker run -p 8000:8000 news-app

Then open http://127.0.0.1:8000/.

Roles
-----

* **Reader** - reads approved articles and subscribes to publishers and
  journalists.
* **Journalist** - writes articles and newsletters.
* **Editor** - reviews and approves articles for their publishers.
* **Publisher** - owns publications and manages their staff.
