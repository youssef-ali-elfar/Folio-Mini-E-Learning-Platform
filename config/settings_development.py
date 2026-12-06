"""Loopback HTTP development configuration."""
import os

from django.core.exceptions import ImproperlyConfigured

from .settings_base import *  # noqa: F403

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    key_file = BASE_DIR / ".local" / "secret-key"
    if not key_file.is_file():
        raise ImproperlyConfigured("Set DJANGO_SECRET_KEY or create the local key as described in README.md.")
    SECRET_KEY = key_file.read_text(encoding="utf-8").strip()

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
