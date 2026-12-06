# Forty discussion questions and answers

These answers describe the inspected implementation. Use CODE_EXPLANATION.md to locate short source excerpts during revision.

## 1. What problem does the project solve?

It gives instructors a place to publish organized lessons and multiple-choice quizzes, and gives students a place to enroll, learn, track completed lessons and review attempts. The instructor can compare roster progress and per-quiz best scores.

## 2. What is the difference between Folio and Mini E-Learning?

Mini E-Learning Platform is the project title. Folio is the visual identity used in the interface. They refer to the same Django application.

## 3. Why do you call the architecture a modular monolith?

One Django project deploys the four domain apps together and uses one SQLite database. accounts, courses, learning and assessments divide ownership of related code and models within that application. config/urls.py composes their routes.

## 4. Which technologies are actually installed?

The verified environment uses Python 3.12.0 and Django 5.2.20. requirements.txt also pins asgiref 3.13.0, sqlparse 0.6.1 and tzdata 2026.6. The browser receives Django-rendered HTML, CSS, local SVGs and a small vanilla JavaScript quiz counter.

## 5. Why use a custom user model from the first migration?

It adds a learning role while retaining Django's identity, password, session and permission features. AUTH_USER_MODEL points to accounts.User, and migrations and foreign keys reference that model consistently. Replacing the user model after data and relations exist would require a much more involved migration.

## 6. How does registration prevent administrative privilege escalation?

RegistrationForm lists username and role as model fields and inherits password handling from UserCreationForm. Role choices are Student and Instructor. Submitted is_staff, is_superuser, groups or user_permissions fields do not become public form fields. Public signup therefore creates ordinary learning accounts.

## 7. How are passwords stored?

UserCreationForm and create_user use Django's password hashing. The source does not save raw passwords in User. The demo command separately generates random passwords for local login and writes them to an ignored credential manifest.

## 8. What happens after registration or login?

The registration view saves the valid user, calls login and redirects to the dashboard router. LoginView handles credential authentication and safe next destinations. accounts.views.dashboard sends each stored role to its workspace.

## 9. Why is logout a POST action?

Logout changes session state. The navigation submits a form with a CSRF token to Django LogoutView. Tests verify that GET does not log out and that missing CSRF protection is rejected when checks are enabled.

## 10. Why are hidden buttons insufficient for authorization?

A user can send a URL or POST directly. role_required checks authenticated role on the server. owned_course scopes the queried record by instructor, and learner endpoints scope by enrollment and published parent course.

## 11. What do 403 and 404 mean in this application's permission flows?

A signed-in student requesting the instructor workspace receives 403. An instructor requesting another owner's object through an owned lookup receives 404. An unauthenticated user requesting an ordinary protected workspace is sent to login.

## 12. What are the ten domain entities?

User, Course, Lesson, Enrollment, LessonProgress, Quiz, Question, Choice, QuizAttempt and QuizAnswer. The abstract model helpers DraftContent and SubmittedRecord share validation logic without adding concrete domain tables.

## 13. How are courses, lessons and quizzes related?

Each Course has one instructor and many Lessons and Quizzes. Each Quiz has many Questions, and each Question has many Choices. The course-to-quiz relation is a ForeignKey, so a course can have multiple quizzes.

## 14. How is publication validated?

Courses start in draft. Course.validate_publication requires at least one lesson and validates each lesson's content fields. The owner's POST publication view runs full_clean before saving the state. A quiz is optional for course publication.

## 15. What is public before a student enrolls?

The catalog selects published courses and exposes summaries, categories, instructor names and lesson counts. The course overview supplies ordered lesson titles. It does not render lesson bodies or video URLs.

## 16. How do search, category filtering and pagination work together?

The catalog filters the published queryset with a case-insensitive OR across title and summary, then applies category when supplied. It orders newest first and paginates nine courses per page. The template retains query parameters when changing pages.

## 17. How do you keep lesson positions valid?

Lesson.Meta requires a positive position and a unique course/position pair. The reorder service checks the submitted full set of IDs and a permutation of ranks. The database rejects duplicate positions even if a bad write bypasses the interface.

## 18. Why does lesson reorder use temporary positions?

Swapping two unique positions one at a time could collide with a value that is still occupied. Inside one transaction the service moves all current positions into an unused range, then writes the final positions. Failure rolls back the temporary movement.

## 19. What does an enrollment represent?

Enrollment links one student to one course with an enrollment timestamp. It is free, and only published courses accept new enrollments through the workflow. The unique student/course constraint permits one record for that pair.

## 20. How do repeated enrollment and completion requests stay safe?

Both workflows use get_or_create in atomic POST handlers, and the corresponding database unique constraints prevent duplicate rows. Repeating the operation returns the existing record and preserves its timestamp.

## 21. How do you stop a student changing a lesson ID in a URL?

published_enrollment resolves the requested course through the session student's enrollment and published state. The lesson is then fetched through enrollment.course.lessons. A foreign lesson cannot match that parent lookup.

## 22. How do you calculate progress?

A LessonProgress row means the lesson is complete. progress_percent divides completed count by current lesson count, uses integer division for a whole percentage and caps the display at 100. A zero denominator returns zero. The database stores completion facts instead of a calculated percentage.

## 23. What happens after adding or reordering lessons?

Adding a lesson increases the denominator and may reopen a course that previously showed 100%. Reordering retains the lesson primary keys, so earlier completion rows retain their meaning. Resume uses the new order to find the first incomplete lesson.

## 24. How is a quiz released?

release_quiz checks that it is a draft with at least one question. Every question needs nonblank text, at least two nonblank choices and exactly one correct choice. Positive unique positions are database constraints. Successful release writes released_at.

## 25. Why is the correct-choice unique constraint not sufficient on its own?

The conditional unique constraint enforces at most one correct choice. It permits zero during draft authoring. Release validation additionally requires exactly one and rejects incomplete drafts.

## 26. What is immutable after release?

The quiz's content and its question and choice set are protected through model validation, draft-scoped authoring views, Admin restrictions and SQLite insert/update guards. Questions and keys cannot be revised under an existing released quiz. An instructor can create another quiz.

## 27. How do you prevent exposing answer keys before submission?

The student view selects option ID, text, position and question ID. AnswerForm builds radio fields from those values, and confirmation renders only the selected text and IDs. Correctness is read during server grading and displayed in an authorized result after submission.

## 28. How are malformed answers rejected?

Each expected question is a required TypedChoiceField with the quiz's eligible options. AnswerForm rejects unexpected field names and repeated values for a question. The grading service compares the exact question set and the choice-to-question mapping again.

## 29. Can a client post its own score?

The form accepts some metadata names, including score/count fields, but the grading calculation does not use those values. record_answers loads eligible Choice records and counts their is_correct flags. Tests submit a tampered count and verify the server's score.

## 30. What is a submission token?

The service signs an enrollment ID, quiz ID and random UUID with Django signing and a specific salt. On POST, read_token verifies the signature and both IDs before accepting the UUID. The token is bound to one student's enrollment and quiz.

## 31. What prevents duplicate attempts on retry?

The UUID is unique in QuizAttempt. The view and service first look up an accepted token for the same enrollment and quiz and return its original result. Immediate SQLite write transactions serialize competing writers. A deliberate retake loads a fresh form with a new UUID.

## 32. Does the token expire automatically?

read_token calls signing.loads without max_age. No maximum age is currently configured. Even when an old form is retained, the taking view rechecks current student role, enrollment, course publication and quiz release.

## 33. How do transactions prevent partial quiz results?

record_answers creates the attempt and inserts its answers within transaction.atomic. If answer insertion fails, the attempt is rolled back. The test suite injects an insertion failure, verifies that no partial rows remain and then retries successfully.

## 34. What exactly do the SQLite triggers protect?

The migration creates nine triggers. They require a draft-first insertion, validate release, reject updates of released quizzes, reject inserts/updates into released question/choice sets, and reject updates of submitted attempts/answers. Application deletion signals and protected foreign keys cover historical deletion through the ORM. These triggers are not a general audit log or protection against every direct raw-SQL operation.

## 35. How is the best score calculated independently for each quiz?

Reporting filters attempts by enrollment and quiz and takes the maximum correct_count. Release fixes the denominator, so that maximum represents the best percentage for that quiz. No-attempt status is displayed separately from a genuine score of zero.

## 36. Who may read an attempt's result?

authorized_entries permits the student owner, the instructor who owns the associated course, or staff with both attempt and answer view permissions. The result is fetched within those eligible enrollments. Other students and instructors cannot retrieve it by changing its ID.

## 37. What happens when a course is withdrawn?

Its status returns to draft. It disappears from public catalog queries, and students cannot open its lesson reader or take its quizzes. Their dashboard retains the enrollment and progress as unavailable. Authorized historical result access remains. Republishing restores eligible access.

## 38. How do reports avoid one query per student?

enrollment_reports combines related objects, a completion count and a subquery for syllabus size. Gradebooks aggregate attempts from enrollment, so learners with no attempts remain present. Tests compare query counts as data grows. Rosters and gradebooks are paginated.

## 39. How do seed data and the frontend support a repeatable demonstration?

seed_demo uses an ignored database-specific manifest, generated ordinary accounts, existing authoring/release/grading services and stable initial submission UUIDs. It initializes activity for new enrollments and preserves existing activity on repeats. Templates share a role-aware shell and components. CSS handles layout and JavaScript only enhances the answered counter.

## 40. What evidence supports correctness, and what is still unverified?

Phase 9 ran 107 tests successfully, along with the system and migration checks. Coverage includes role isolation, privacy, validation, repeat requests, grading rollback, concurrent submission, reports, Admin and runtime settings. Earlier phases recorded a fresh-environment setup rehearsal and four-width browser checks. Real public TLS infrastructure, physical-device and screen-reader review still require manual work. Tests are evidence for covered behavior, not proof that every possible failure is eliminated.
