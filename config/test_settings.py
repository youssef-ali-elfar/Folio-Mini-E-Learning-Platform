"""Startup policy tests use subprocesses to keep settings imports isolated."""
import json
import os
import secrets
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase


class ReleaseSettingsTests(SimpleTestCase):
    def environment(self):
        environment = {name: value for name, value in os.environ.items() if not name.startswith("DJANGO_")}
        environment.update({
            "DJANGO_SETTINGS_MODULE": "config.settings_production",
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "DJANGO_ALLOWED_HOSTS": "folio.example.test",
            "DJANGO_DATABASE_PATH": str(settings.BASE_DIR / ".local" / "settings-test.sqlite3"),
            "DJANGO_STATIC_ROOT": str(settings.BASE_DIR / ".local" / "settings-static"),
        })
        return environment

    def launch(self, code, environment):
        return subprocess.run([sys.executable, "-B", "-c", code], cwd=settings.BASE_DIR,
                              env=environment, text=True, capture_output=True, timeout=20)

    def test_production_requires_explicit_configuration(self):
        for variable in ("DJANGO_SECRET_KEY", "DJANGO_ALLOWED_HOSTS", "DJANGO_DATABASE_PATH", "DJANGO_STATIC_ROOT"):
            environment = self.environment()
            del environment[variable]
            result = self.launch("import config.settings_production", environment)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(variable, result.stderr)

    def test_production_rejects_insecure_values(self):
        cases = [("DJANGO_SECRET_KEY", "short"), ("DJANGO_ALLOWED_HOSTS", "*"),
                 ("DJANGO_CSRF_TRUSTED_ORIGINS", "http://folio.example.test"),
                 ("DJANGO_DATABASE_PATH", "relative.sqlite3")]
        for name, value in cases:
            with self.subTest(name=name):
                environment = self.environment()
                environment[name] = value
                self.assertNotEqual(self.launch("import config.settings_production", environment).returncode, 0)

    def test_static_storage_cannot_expose_database(self):
        environment = self.environment()
        environment["DJANGO_DATABASE_PATH"] = environment["DJANGO_STATIC_ROOT"] + "/private.sqlite3"
        result = self.launch("import config.settings_production", environment)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside the static", result.stderr)

    def test_production_transport_and_deployment_checks(self):
        code = """
import django
django.setup()
from django.conf import settings
from django.core.checks import run_checks
from django.test import Client
client = Client(HTTP_HOST="folio.example.test")
assert client.get("/accounts/login/").status_code == 301
response = client.get("/accounts/login/", secure=True)
assert response.status_code == 200
assert response.cookies["csrftoken"]["secure"]
assert response["Strict-Transport-Security"] == "max-age=3600"
assert response["X-Frame-Options"] == "DENY"
assert response["X-Content-Type-Options"] == "nosniff"
assert not settings.DEBUG
assert settings.SESSION_COOKIE_SECURE
assert settings.SECURE_PROXY_SSL_HEADER is None
assert {item.id for item in run_checks(include_deployment_checks=True)} == {"security.W005", "security.W021"}
print("production policy passed")
"""
        result = self.launch(code, self.environment())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("production policy passed", result.stdout)

    def test_proxy_trust_requires_explicit_opt_in(self):
        environment = self.environment()
        environment["DJANGO_TRUST_PROXY_SSL_HEADER"] = "1"
        code = """
import django
django.setup()
from django.test import Client
assert Client(HTTP_HOST="folio.example.test", HTTP_X_FORWARDED_PROTO="https").get("/accounts/login/").status_code == 200
"""
        result = self.launch(code, environment)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_default_development_keeps_loopback_and_database(self):
        environment = self.environment()
        environment["DJANGO_SETTINGS_MODULE"] = "config.settings"
        del environment["DJANGO_DATABASE_PATH"]
        code = """
import json
from django.conf import settings
print(json.dumps([settings.DEBUG, settings.ALLOWED_HOSTS, str(settings.DATABASES["default"]["NAME"])]))
"""
        result = self.launch(code, environment)
        self.assertEqual(result.returncode, 0, result.stderr)
        debug, hosts, database = json.loads(result.stdout)
        self.assertTrue(debug)
        self.assertEqual(hosts, ["localhost", "127.0.0.1", "[::1]"])
        self.assertEqual(database, str(settings.BASE_DIR / "db.sqlite3"))
