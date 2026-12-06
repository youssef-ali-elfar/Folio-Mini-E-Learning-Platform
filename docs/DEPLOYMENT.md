# Deployment preparation

Phase 8 prepares configuration and verifies it locally. Public hosting still needs an approved host, TLS termination, a production application server and a tested storage and backup plan. The existing Folio interface and SQLite schema are retained.

## Select the configuration

| Module | Purpose |
|---|---|
| config.settings_base | Shared apps, middleware, templates, SQLite options and password validators |
| config.settings_development | Loopback HTTP, local static serving and the existing ignored key file |
| config.settings | Compatibility alias for development, used by current local commands |
| config.settings_production | Explicit environment configuration, DEBUG disabled, secure transport and cookies |

manage.py, WSGI and ASGI honor DJANGO_SETTINGS_MODULE. Local commands default to config.settings. A hosted service must set DJANGO_SETTINGS_MODULE=config.settings_production in its service configuration before starting its worker. Set it for the management commands used by the same release.

## Production environment

The application reads process environment variables. Supply them through the hosting service's secret and environment configuration. It does not load .env files automatically.

| Variable | Required value |
|---|---|
| DJANGO_SETTINGS_MODULE | config.settings_production |
| DJANGO_SECRET_KEY | Independently generated random key, at least 50 characters. Persist across worker restarts. |
| DJANGO_ALLOWED_HOSTS | Comma-separated explicit hostnames, without schemes, ports or wildcards |
| DJANGO_DATABASE_PATH | Absolute path to the persistent SQLite file |
| DJANGO_STATIC_ROOT | Absolute path for collected public static files |
| DJANGO_CSRF_TRUSTED_ORIGINS | Optional comma-separated HTTPS origins, when additional cross-origin trusted form sources are needed |
| DJANGO_TRUST_PROXY_SSL_HEADER | Default 0. Use 1 only under the controlled proxy conditions below. |
| DJANGO_DEBUG | Development only. Production always uses DEBUG=False. |

Use a separate production signing key from the local development key. Production refuses to fall back to .local/secret-key. Changing the key invalidates sessions and outstanding signed submission forms. Keep keys and demo credentials outside source control and outside directories served by the web server.

Production rejects missing configuration, relative storage paths, wildcard allowed hosts, HTTP trusted origins and placing the database within the public static directory. Database and static parent directories must exist and be writable by the service identity.

## Persistent storage and release commands

SQLite needs a persistent local filesystem, including write access to the database directory for journal and other SQLite sidecar files. Keep it outside a source directory that deployment replaces, and outside every static or publicly served directory. Do not use ephemeral container storage or synchronize a live database through a cloud file-sync client.

For a local configuration rehearsal, the following paths stay under the workspace. Replace the example host with the approved hostname in a real service. These commands prepare directories and configure the current PowerShell session.

~~~powershell
New-Item -ItemType Directory -Force .local\production, staticfiles | Out-Null
$env:DJANGO_SETTINGS_MODULE = "config.settings_production"
$env:DJANGO_SECRET_KEY = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
$env:DJANGO_ALLOWED_HOSTS = "folio.example.test"
$env:DJANGO_DATABASE_PATH = "D:\Mini-E-Learning\.local\production\folio.sqlite3"
$env:DJANGO_STATIC_ROOT = "D:\Mini-E-Learning\staticfiles"
.\.venv\Scripts\python.exe manage.py check --deploy
~~~

That key is temporary until stored in the approved secret configuration. Generate a key once for each environment and reuse it. Do not run the key-generation line on every service restart.

Before an approved release, back up the existing deployment database and stop writers during migrations. With the service's environment selected, run migrate, migrate --check and collectstatic --noinput. Run check --deploy and review each warning. Then start the selected production WSGI or ASGI server with config.wsgi:application or config.asgi:application. A hosting platform may supply the server. Choose and pin any additional server package before adding it to the deployment environment. The development runserver is for the five-person local demonstration.

The static server serves only the collected directory under /static/. Serve both application and static traffic over HTTPS. A collectstatic rehearsal verifies file collection, and the real host must separately verify its static routing.

## HTTPS and reverse proxy

Production redirects HTTP to HTTPS and sets Secure on session and CSRF cookies, HttpOnly on session cookies, nosniff and frame denial headers. Form submissions retain Django's CSRF validation and same-origin policy.

A reverse proxy terminating TLS must forward the correct scheme. Enabling DJANGO_TRUST_PROXY_SSL_HEADER=1 makes Django trust X-Forwarded-Proto: https. Enable it only when the application worker is reachable exclusively through a controlled proxy that removes client-supplied forwarding headers and sets its own value. Keep it disabled when the application server already provides the correct HTTPS scheme. Verify that HTTPS requests stay HTTPS without a redirect loop and HTTP requests redirect once.

HSTS initially uses a one-hour max-age. Review the policy after proving stable HTTPS. Two deployment advisories remain visible by design.

| Check | Current policy and decision |
|---|---|
| security.W005 | HSTS does not include subdomains. Enable only after every relevant subdomain supports HTTPS. |
| security.W021 | HSTS preload is disabled. Browser preload enrollment needs a separate domain-owner decision and a suitable long-lived policy. |

The development profile reports W004, W008, W012, W016 and W018 because it serves local HTTP with DEBUG. Production resolves those five findings. W005 and W021 are not silenced.

## SQLite integrity and operating limits

Apply every committed migration, including assessments.0002_assessment_write_guards. It installs nine SQLite triggers that prevent invalid release and mutation of released or submitted records. A database copied from an older release needs migrations. Do not reconstruct production data through bulk export/import that discards triggers.

SQLite serializes writes. Immediate transactions preserve ordering and repeated-submission behavior, but long writes can block other requests. Use one application instance with modest concurrency, keep transactions short and monitor lock errors. A network filesystem, many replicas sharing the same file, or sustained high write throughput requires a new capacity and architecture decision.

Use SQLite's online backup API for a live consistent backup, or stop the application before taking a filesystem backup. Include the current persistent signing-key configuration in the recovery plan through the approved secret store. Keep database backups private and test restoration into an isolated path, checking PRAGMA integrity_check, PRAGMA foreign_key_check, migration state and trigger presence before accepting a backup.

## Accounts and release acceptance

Create administrative users through the local management command under the selected environment and enter credentials interactively. The demo seed command is intended for isolated rehearsal and team demonstration. A real service should have a deliberate account policy, request-rate limits and operational logging that avoids passwords and tokens.

Before public hosting approval, verify the actual domain, certificate, proxy isolation, secure login/logout, static files, backups, restore procedure, filesystem access and student/instructor authorization. Repeat the test suite whenever the application or dependencies change. Current checks cover application integrity and local startup, not an unconfigured public host.
