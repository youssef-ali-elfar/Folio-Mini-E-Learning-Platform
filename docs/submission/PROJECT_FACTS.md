# Folio — Mini E-Learning Platform

## Project identity and overview

Mini E-Learning Platform is University Hard Project No. 29, worth 15 marks in the project brief. Folio is the application's interface identity. Five university students can demonstrate a complete journey from instructor course authoring to student enrollment, lesson completion, quiz submission and instructor reporting.

This document records facts observed in the current source. The individual students' names, IDs, course name, supervisor and submission deadline have not been supplied. Add the real details to the report cover.

## Technologies and architecture

| Area | Actual implementation |
|---|---|
| Runtime | Python 3.12.0 in the existing .venv |
| Web framework | Django 5.2.20 |
| Other pinned packages | asgiref 3.13.0, sqlparse 0.6.1 and tzdata 2026.6 |
| Database | SQLite with immediate write transactions and Django migrations |
| Frontend | Django templates, HTML5, CSS3, local SVG artwork and vanilla JavaScript |
| Authentication | Custom AbstractUser model, Django sessions and built-in authentication views |
| Administration | Django Admin |
| Structure | Modular monolith with accounts, courses, learning and assessments |
| Tests | Django TestCase, SimpleTestCase, TransactionTestCase and Django test clients |
| Version control state | Local Git repository is initialized. At inspection it had no commits or tracked files. |
| Runtime configuration | Shared settings, development profile and explicitly selected production profile |

A request enters the URL configuration, passes through Django middleware, then reaches a view. Forms validate submitted input. Role and object checks scope queries before private data is read or written. Templates render the response. Multi-record operations use atomic service functions. There is one Django application deployment and one SQLite database. [Architecture](../ARCHITECTURE.md)

## Implemented capabilities

| User | Available capabilities |
|---|---|
| Visitor | Landing page, published course previews, catalog search by title/summary, category filtering, pagination and public syllabus titles |
| Student | Public registration, login/logout, free enrollment, protected lesson reader, ordered navigation, completion tracking, resume, per-quiz retakes, results and history |
| Instructor | Public registration, own-course management, draft previews, publication/withdrawal, lesson ordering, quizzes, roster and gradebooks |
| Administrator | Permission-controlled Django Admin, account management, validated content editing, release action and historical record inspection |

Lessons contain text and optional external HTTP/HTTPS video links. Quizzes contain single-answer multiple-choice questions. Released questions and keys are immutable. A student can take unlimited deliberate attempts, and best scores are calculated independently per quiz. Learning progress uses completed lessons and is independent of quiz scores.

The shared interface has desktop role navigation, a mobile menu, responsive cards and tables, labeled forms, visible keyboard focus and reduced-motion support. The local script counts selected quiz answers. Forms and confirmation remain usable without JavaScript. [Design system](../DESIGN_SYSTEM.md)

## Database entities and relationships

There are ten concrete domain models. Abstract helper models do not create tables. Django also maintains framework tables for permissions, groups, sessions, admin logs, content types and migration history.

| Model | Owning app | Main fields and relationships |
|---|---|---|
| User | accounts | AbstractUser identity and password hash, learning role, staff flags and permissions. One instructor teaches many courses. One student has many enrollments. |
| Course | courses | Instructor FK, title, summary, category, draft/published status and timestamps. Has many lessons, enrollments and quizzes. |
| Lesson | courses | Course FK, title, body, optional video_url and positive position. Has completion records. |
| Enrollment | learning | Student FK, course FK and enrolled_at. Connects one student to one course, with many completions and attempts. |
| LessonProgress | learning | Enrollment FK, lesson FK and completed_at. One row denotes a completed lesson. |
| Quiz | assessments | Course FK, title, instructions and nullable released_at. Each course may have several quizzes. |
| Question | assessments | Quiz FK, prompt and positive position. Has multiple choices. |
| Choice | assessments | Question FK, text, positive position and is_correct. Release requires exactly one key per question. |
| QuizAttempt | assessments | Enrollment FK, quiz FK, unique UUID submission_token, correct_count, question_count and submitted_at. |
| QuizAnswer | assessments | Attempt FK, question FK and selected_choice FK. Unique per attempt/question. |

Course deletion can cascade to eligible draft content. Protected learning and assessment references, application deletion checks and signals preserve history. Nine SQLite triggers validate release and freeze inserts/updates that would change released content or submitted records. Raw database access needs separate operational controls. [Full ERD and constraints](../ERD.md)

## Important source locations

| Path | What an examiner can inspect |
|---|---|
| accounts/models.py, forms.py, views.py and permissions.py | Custom user, registration fields, role routing and backend role checks |
| courses/models.py, views.py and services.py | Publication, catalog filtering, ownership, deletion and atomic lesson ordering |
| learning/models.py, views.py and selectors.py | Enrollment uniqueness, completion history, access and progress reports |
| assessments/models.py, forms.py, views.py and services.py | Immutable content, answer validation, signed tokens and grading |
| assessments/reports.py and admin.py | Student/instructor result authorization and administrative restrictions |
| assessments/migrations/0002_assessment_write_guards.py | Nine reversible SQLite trigger definitions |
| courses/management/commands/seed_demo.py and courses/demo_data.py | Repeat-safe demo generation and original teaching content |
| config/settings_base.py, settings_development.py and settings_production.py | Database options, local setup and secure runtime policy |
| templates/components/, templates/learning/ and templates/assessments/ | Shared shell, learning pages, quiz and results |
| static/css/site.css and static/js/quiz.js | Design tokens, responsive behavior and answered counter |

## Demo dataset

The seed command initially creates 3 instructors, 10 students, 6 published courses, 30 lessons, 12 released quizzes, 60 questions, 240 choices, 40 enrollments, 96 lesson completions, 100 attempts and 500 answers. These are seed-defined counts, and presentation activity may increase them. Existing records are additional. Credentials are generated into an ignored local manifest and must be kept out of the submission. [Demo guide](../DEMO_GUIDE.md)

## Verification evidence

During Phase 9 preparation, the existing interpreter executed the following commands successfully.

| Command | Actual result |
|---|---|
| manage.py check | No issues, 0 silenced |
| manage.py makemigrations --check --dry-run | No changes detected |
| manage.py migrate --check | Successful exit, no pending migrations |
| manage.py test | 107 passed in 38.241 seconds |

The test runner created and destroyed its isolated test database. Phase 8 separately recorded 107 passing tests in the original environment and 107 in a freshly downloaded virtual environment. Its production-profile rehearsal migrated a new SQLite file, collected static files and checked secure request behavior and all nine triggers. Those are recorded Phase 8 results. Phase 9 did not repeat the dependency download. [Release evidence](../RELEASE_CHECKLIST.md)

Ten existing screenshots were captured during Phase 6 against an isolated fixture database. Their names and evidence are documented in the design system. They are genuine earlier captures and need captions identifying their context. [Existing screenshots](../screenshots/)

## Limitations and pending work

- SQLite serializes writes and is intended here for modest local use. The trigger migration is SQLite-specific.
- Production configuration exists, while a public host, TLS certificate, proxy, application server and backup operation still need approval and real infrastructure verification.
- The production deployment check retains W005 and W021 for HSTS subdomains and preload policy. The development profile reports its five expected local HTTP/DEBUG warnings.
- Physical-device and screen-reader checks remain manual. Earlier browser checks covered four viewport widths.
- There is no question explanation field. Results show selected and correct choices. Tokens have no configured expiration because read_token supplies no max_age.
- The supplied source does not include a finished academic report or recorded videos. This submission pack supports preparing those deliverables.
- The university's report page limit, required file formats, naming convention and upload instructions have not been provided. Confirm them before packaging.
