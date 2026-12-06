# Architecture

One Django project serves HTML forms, templates, static assets, sessions, the SQLite database and Django Admin. The browser submits ordinary HTTP requests. The server authenticates the session and authorizes each protected operation before reading private content or changing state.

## Implemented components

| Component | Responsibility |
|---|---|
| config | Settings, middleware, root URL configuration, WSGI and ASGI entry points. AUTH_USER_MODEL resolves to accounts.User before the initial migration. |
| accounts | AbstractUser subclass, role choices and constraint, public and admin forms, registration, shared role decorator, auth URLs and dashboard redirect. |
| courses | Role-protected instructor dashboard, course and lesson models, owner-scoped editors and preview, validated publication and ordering, public catalog and syllabus. |
| learning | Owns free enrollment, completion, student dashboard, ordered lesson reader, shared progress queries and instructor roster reads. |
| assessments | Owns quiz authoring, release validation, signed submission tokens, atomic grading, historical results and gradebooks. |
| templates and static | Shared navigation, authentication layouts, role-specific dashboards, permission error page and responsive site CSS. Local assets and system fonts keep the pages self-contained. |

## Current request paths

| Path | Entry and behavior |
|---|---|
| / | Guests see the public Folio landing page with the three newest published courses. Authenticated visitors redirect to the account dashboard router. |
| /accounts/register/ | GET shows a Django form. Valid POST creates an ordinary account, hashes its password, starts a session and redirects to the dashboard router. |
| /accounts/login/ | Django LoginView validates credentials. A safe local return path takes precedence over the default dashboard redirect. |
| /accounts/logout/ | Django LogoutView ends the session via CSRF-protected POST. |
| /accounts/dashboard/ | Login required. Dispatch using the persisted learning role. |
| /student/ and /instructor/ | Direct requests check the learning role again. A guest goes to login and a signed-in user with the wrong role receives 403. |
| /admin/ | Django Admin handles staff authentication and model permissions. The custom user admin exposes the learning role on add and edit forms. |

The learning role and administrative flags are independent. Public registration explicitly lists writable model fields. It cannot assign groups or administrative privileges. The role decorator enforces workspace access independently of templates. Authoring looks up each course through its instructor and each lesson through its parent. Public queries filter by publication. Student content queries require an enrollment belonging to the session user and an actively published course.

## Course delivery routes and transactions

| Path | Behavior |
|---|---|
| /courses/ | Public catalog. GET parameters q, category and page combine search, filtering and pagination. |
| /courses/<id>/ | Published overview and ordered lesson titles. Private lesson fields are excluded from the syllabus query. |
| /instructor/ | Instructor's own courses, statuses and management links. |
| /instructor/courses/new/ | Create a draft. |
| /instructor/courses/<id>/edit/, preview/, delete/ | Owned course details, private preview and draft deletion with confirmation. |
| /instructor/courses/<id>/publish/, withdraw/ | POST-only publication transitions with CSRF. |
| /instructor/courses/<id>/lessons/ | Syllabus management. Relative new/ adds a lesson and order/ accepts a complete reorder by POST. |
| /instructor/courses/<id>/lessons/<lesson_id>/edit/, delete/ | Edit or confirm deletion of a lesson within the owned course. |

SQLite uses immediate transactions for atomic write operations. This takes the database write lock before reading sequence or publication state. Public reads run outside these transactions. Appending a lesson chooses the next position within the transaction. Reorder checks IDs and positions, shifts existing rows to unused positions, and writes the final sequence in the same transaction.

Model forms validate course and lesson content. Course.clean enforces the publication rule for instructor and admin forms. Instructor mutations recheck ownership and deletion eligibility. Admin disables bulk deletion on these two models and checks individual deletion eligibility. Admin can reassign a course to another instructor. An instructor with assigned courses must transfer them before changing learning role. A student with enrollment history retains the student role. The instructor form never accepts a submitted owner or status.

## Domain operations by phase

- **Course delivery.** Start courses as drafts. The owner may edit the text, optional external video link and order of lessons. Validate the complete submitted sequence and move positions transactionally. Publishing opens the catalog overview. Withdrawal closes student content access and retains records.
- **Enrollment and progress.** A student enrolls in a published course through a POST. Use uniqueness and repeat-safe writes for enrollment and completion. Student reads resolve through their enrollment. Join course-owned enrollments to build an instructor roster, including learners without activity.
- **Assessment authoring.** The course editor links to a list of zero or more quizzes with individual draft or released status. Instructors can edit a draft, release a valid quiz, or create a new quiz. Released question sets and keys are immutable. Admin uses the same release service and draft edit rules.
- **Assessment submission.** Scope a released quiz through the enrolled, published course. Render prompts and choice identifiers without correctness metadata. Validate every submitted answer against the expected set. Perform server grading, insert the attempt, and insert all answers in one transaction. A fresh form allows a new attempt and an accepted token is safe to retry.
- **Reporting.** Keep all submitted scores. Scope each best-score query to one enrollment and one quiz. Both dashboards should reuse that query. Aggregate progress by enrollment and prefetch related rows to avoid one query per learner.
- **History.** Protect learning and assessment records from cascades. Enforce the same history rules through Admin. Keep account deactivation and course withdrawal available when records must be retained.

## Structure and dependencies

Use model relations from courses to accounts, from learning to courses and accounts, and from assessments to courses and learning. The instructor dashboard may compose read functions from other apps without creating reverse model relations. Course lesson appends and reorders live in courses/services.py. learning/selectors.py builds progress reports shared by student and instructor views.

The local database resides at the project root. Secrets come from the environment or the ignored local key. Django sessions, authentication middleware, CSRF protection, password validators and autoescaping are enabled. The local configuration targets development on loopback hosts.

## Enrollment, reader and reports

| URL | Access and behavior |
|---|---|
| /student/ | Current student's course cards, totals, availability and progress. |
| /student/courses/<id>/enroll/ | CSRF-protected POST for free enrollment in a published course. Guests return to the course overview after login. |
| /student/courses/<id>/learn/ | Resume the first incomplete lesson in syllabus order, or review completed lessons. |
| /student/courses/<id>/lessons/<lesson_id>/ | Show the enrolled student's current lesson, navigation, progress and optional video. |
| /student/courses/<id>/lessons/<lesson_id>/complete/ | CSRF-protected POST. Look up the lesson through the owned enrollment's published course. |
| /instructor/courses/<id>/students/ | Owner-scoped roster, ordered by username and paginated in groups of 25. |

Enrollment and completion use get_or_create inside immediate SQLite transactions. Published state and course membership are checked before writing. The unique constraints also protect repeats at the database boundary. Course withdrawal changes visibility immediately, and republishing restores access to the same records.

The reader marks the ordered syllabus with a correlated existence check for this enrollment's completions. Dashboard and roster queries count completion rows and get the syllabus size with a grouped subquery. Related courses and users are loaded with the report. The instructor dashboard counts distinct lessons and enrollments to avoid multiplying displayed counts. Tests compare query counts as the number of courses and students grows.

## Assessment routes and operations

The assessed deployment uses SQLite. Reversible database triggers guard bulk content and result writes, while ordinary form submissions receive model or service validation messages. A database engine change would require porting these triggers.

All paths below are relative to /assessments/.

| Path | Purpose |
|---|---|
| courses/<course_id>/quizzes/ and new/ under that list | Owner's quiz list and create form |
| quizzes/<id>/builder/, preview/, edit/, delete/, release/ | Owner's builder, private preview, draft metadata, deletion confirmation and POST release |
| quizzes/<id>/questions/new/ and questions/<question_id>/edit/ or delete/ | Add, order, edit or remove questions and choices in an owned draft |
| quizzes/<id>/take/ | Enrolled student's GET form, POST review and POST confirmation |
| results/<attempt_id>/ | Authorized historical result with submitted and correct answers |
| quizzes/<id>/history/<enrollment_id>/ | Paginated attempts for one student and quiz |
| quizzes/<id>/gradebook/ | Owner's paginated course enrollment list with attempts and best score on this quiz |

A fresh quiz form receives a signed enrollment ID, quiz ID and random UUID. Confirmation retains the token and selected IDs. The server verifies the signature and bindings, and looks up an accepted UUID before grading. SQLite immediate transactions serialize competing writers. A committed duplicate returns its existing result. A fresh retake gets a different UUID. Invalid fields or a failed answer insert produce no partial records.

The student form queries only option IDs, order and text. The optional local script counts answered groups. Server-rendered confirmation works without it. The grading service reads answer keys only on submission. The result view retrieves keys after checking result access. Owners and authorized staff can read historical results following withdrawal. Staff access to the application result view requires permission to view both attempts and answers.

The dashboard groups released quizzes by enrolled course and aggregates only the current student's attempts. The per-quiz gradebook aggregates from enrollment, preserving zero-attempt rows. Because the denominator is fixed at release, the maximum correct count is the best score. Percentages are calculated at display time and rounded down. Lesson completion is independent.

## Phase 7 demo provisioning

The courses management command seed_demo owns an original six-course curriculum in courses/demo_data.py. The database-specific ignored manifest reserves generated account credentials before writes and is replaced atomically. A single immediate transaction contains provisioning. Accounts are recognized by their manifest identity, and a conflict stops the run. Course records are created under those instructors, lessons use append_lesson, question creation uses save_question, release uses release_quiz and initial attempts use record_answers with stable UUIDs. Existing enrollments receive no replacement activity. This lets a repeat preserve changes made during the live demonstration.

Model validation and database constraints apply throughout. No migration or schema change is introduced in Phase 7. Database provisioning is tested against a fresh migrated SQLite database and the existing database is checked row-for-row for preservation.

## Release settings

config.settings_base owns common configuration. config.settings_development retains loopback HTTP and local key fallback, and config.settings remains its compatibility entry point. The hosted service must explicitly select config.settings_production, which requires an environment signing key, allowed hosts and absolute database/static paths. Production enforces HTTPS and secure cookies. Trust in a proxy forwarding header requires explicit opt-in. Database transactions and assessment trigger migrations are unchanged. Deployment and persistence requirements are in DEPLOYMENT.md.
