"""Sphinx configuration for the News App documentation."""

import os
import sys

import django

# Make the Django project importable and load its settings so autodoc can
# import models and views. SQLite avoids needing a MariaDB server.
sys.path.insert(0, os.path.abspath("../.."))
os.environ["DJANGO_SETTINGS_MODULE"] = "news_project.settings"
os.environ.setdefault("USE_SQLITE", "1")
django.setup()

project = "News App"
copyright = "2026, News App Developer"
author = "News App Developer"
release = "1.0"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.viewcode",
    "sphinx.ext.napoleon",
]
autodoc_member_order = "bysource"

templates_path = ["_templates"]
exclude_patterns = []

html_theme = "alabaster"
html_static_path = ["_static"]
