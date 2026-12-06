"""HTTPS production configuration, explicitly selected by the service environment."""
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

from .settings_base import *  # noqa: F403


def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Set {name} for production.")
    return value


def storage_path(name):
    value = Path(required(name))
    if not value.is_absolute():
        raise ImproperlyConfigured(f"{name} must be an absolute path.")
    return value.resolve()


SECRET_KEY = required("DJANGO_SECRET_KEY")
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be a strong, independently generated production key.")

DEBUG = False
ALLOWED_HOSTS = [host.strip() for host in required("DJANGO_ALLOWED_HOSTS").split(",")]
if any(not host or not re.fullmatch(r"[a-zA-Z0-9.-]+|\[[0-9a-fA-F:]+\]", host) for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must list explicit hostnames without schemes, ports or wildcards.")
if any(host.startswith(".") or ".." in host for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Use explicit, valid hostnames in DJANGO_ALLOWED_HOSTS.")

CSRF_TRUSTED_ORIGINS = [
    origin.strip() for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if origin.strip()
]
for origin in CSRF_TRUSTED_ORIGINS:
    parsed = urlsplit(origin)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment or "*" in origin:
        raise ImproperlyConfigured("DJANGO_CSRF_TRUSTED_ORIGINS must contain HTTPS origins without paths or wildcards.")

DATABASES["default"]["NAME"] = storage_path("DJANGO_DATABASE_PATH")
STATIC_ROOT = storage_path("DJANGO_STATIC_ROOT")
database_file = DATABASES["default"]["NAME"]
if STATIC_ROOT == database_file or STATIC_ROOT in database_file.parents:
    raise ImproperlyConfigured("Keep the SQLite database outside the static serving directory.")
if (STATIC_ROOT == BASE_DIR or STATIC_ROOT in BASE_DIR.parents
        or STATIC_ROOT == BASE_DIR / "static" or BASE_DIR / "static" in STATIC_ROOT.parents):
    raise ImproperlyConfigured("Use a dedicated static collection directory outside the source static directory.")

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
SECURE_REFERRER_POLICY = "same-origin"

# Enable only when a controlled proxy strips client-supplied forwarding headers.
if os.environ.get("DJANGO_TRUST_PROXY_SSL_HEADER", "0") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
