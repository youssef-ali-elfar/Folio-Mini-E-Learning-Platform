# Working in Mini E-Learning

This repository belongs to a five-student university team. Phase 8 covers final release preparation and separate runtime settings. Read docs/DESIGN_SYSTEM.md for interface changes and docs/DEMO_GUIDE.md for the demonstration. Stop after Phase 8 for review. Consult docs/DEPLOYMENT.md and docs/RELEASE_CHECKLIST.md before proposing a release. Confirm the latest requested phase when work resumes.

## Working agreements

- Work inside this repository. On Windows, invoke the existing environment explicitly with `.\.venv\Scripts\python.exe`.
- Use Python 3.12.0, Django 5.2.20, SQLite, Django templates, CSS, and vanilla JavaScript. Keep the system a modular monolith.
- Keep changes in the owning app. Use readable Django forms, views, ORM queries, and URL names. Add transactional service functions when a feature writes related records together.
- Use `accounts.User` from the first migration. Reference users with `settings.AUTH_USER_MODEL` in relations and `get_user_model()` for runtime lookup outside the accounts app.
- Public signup accepts Student and Instructor. Enforce access on every protected view. Django staff flags and permissions control administration. Preserve Django password validation, autoescaping, CSRF, and POST logout.
- Preserve enrollment and completion history. Scope student writes to the current student and a published course, and scope every lesson to its parent. Keep enrollment free and aggregate reporting queries. Support multiple quizzes per course. Freeze released quiz content, validate submissions on the server, and calculate each quiz's best score independently.
- Keep the environment, signing keys, credentials, databases, and database sidecars out of Git. Keep project migrations in version control when commits are authorized. Inspect Git status before staging. Obtain authorization before committing or pushing.
- Run the system check, migration drift check, and test suite with the project interpreter. Record actual results. Use the commands in README.md.

## Ownership

| App | Area |
|---|---|
| accounts | Users, signup, authentication integration, role checks and dashboard routing |
| courses | Instructor workspace, course and lesson authoring, catalog and publication |
| learning | Student workspace, enrollment, lesson completion and roster reads |
| assessments | Quiz authoring, immutable release, grading, attempt history and per-quiz results |

The requirements, ERD, architecture, and roadmap in `docs/` describe the approved target. README.md identifies the features available today.

## Assessment changes

Use the shared release service for publication in both instructor and Admin workflows. Keep option correctness out of the student form and its confirmation page. Scope results by learner, course owner or authorized staff. Keep eligibility checks, token replay lookup, server grading and answer insertion within the same write transaction. Include the file-backed concurrent replay test when running the assessment suite.
