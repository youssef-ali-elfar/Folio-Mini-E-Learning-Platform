# Release checklist

Phase 8 prepares the release for review. Record the command results in the review report before approving further work.

## Verified locally

- [x] Run the prior 101-test baseline before editing.
- [x] Obtain approval before downloading dependencies.
- [x] Create an isolated Python 3.12 virtual environment under the workspace.
- [x] Install all four exact versions from requirements.txt using PyPI.
- [x] Run pip check in the isolated environment.
- [x] Split shared, development and production settings.
- [x] Preserve the existing local command entry point.
- [x] Require production secrets, explicit hosts and absolute storage paths.
- [x] Enable HTTPS redirect and secure cookies in production.
- [x] Document the two remaining HSTS advisories.
- [x] Check tracked and candidate source files against local key and demo passwords.
- [x] Check Git exclusions for credentials, environments, databases and sidecars.
- [x] Prepare Windows setup and production storage instructions.

## Verify before the Phase 8 review

- [x] Finish full tests in both virtual environments and record the exact counts.
- [x] Confirm the fresh SQLite migrations, triggers and secure request smoke test.
- [x] Confirm no migration drift or pending migrations.
- [x] Compare the original database file hash after all checks.
- [x] Review README.md, DEPLOYMENT.md and this checklist together.

## Required before any public deployment

- [ ] Obtain explicit deployment approval.
- [ ] Select a host and supported production WSGI or ASGI server.
- [ ] Set the service's DJANGO_SETTINGS_MODULE to config.settings_production.
- [ ] Store a persistent production signing key in the approved secret configuration.
- [ ] Configure actual ALLOWED_HOSTS and any required HTTPS trusted origins.
- [ ] Provision persistent local SQLite storage and a separate static serving directory.
- [ ] Configure HTTPS for application and static files.
- [ ] Review proxy scheme forwarding and prevent direct worker exposure.
- [ ] Review HSTS subdomains, duration and preload with the domain owner.
- [ ] Back up existing data before migration and rehearse isolated restoration.
- [ ] Apply all migrations and confirm SQLite guards remain present.
- [ ] Collect static files and verify real web-server routing.
- [ ] Test real HTTPS login, CSRF, logout, roles and result history.
- [ ] Define request limits, monitoring, error handling and account management.
- [ ] Run manual physical-device and screen-reader review.
- [ ] Approve any Git commit, push or deployment as a separate action.

## Recorded Phase 8 results

The existing environment passed the 101-test baseline in 57.511 seconds. After adding six configuration tests, the original environment passed 107 tests in 72.498 seconds and the freshly downloaded environment passed 107 in 72.432 seconds. Both full suites use the development profile and Django's isolated test database. A separate production-profile rehearsal migrated a fresh SQLite file, collected static assets, checked HTTP redirects, HTTPS request behavior, secure session and CSRF cookies, authenticated enrollment and quiz access, and proved a released-quiz update was rejected. All nine database guards were present.

The original database file's SHA-256 remained unchanged. Its SQLite integrity and foreign-key checks passed. Dependency versions matched requirements.txt and pip check passed. The local key and generated demo passwords were absent from tracked and candidate source files; ignore checks covered those files, local environments, databases and sidecars. The repository currently has no tracked files or commits, and nothing was staged during this phase.

The production deployment check has two documented HSTS advisories, W005 and W021. No public host, certificate, proxy or application server has been deployed. Real TLS and infrastructure validation remains in the checklist above.
