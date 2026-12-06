# Requirements and acceptance criteria

The approved target is a responsive university LMS with free enrollment and multiple quizzes per course. Phase 2 delivers FR-01, FR-02, and the role and dashboard foundations of FR-03, FR-15, FR-16, and FR-17. Phase 3 implements FR-04 through FR-08, instructor dashboard course management, and the course and lesson portions of FR-17. Phase 4 implements FR-09 through FR-11 and the enrollment, completion, dashboard, roster and learning-history portions of FR-03, FR-05 and FR-15 through FR-17. Phase 5 implements FR-12 through FR-14 and the results and assessment administration portions of FR-15 through FR-17.

## Functional requirements

| ID | User story | Observable acceptance criteria |
|---|---|---|
| FR-01 | As a visitor I can register as a student or instructor. | Either role creates a nonstaff, nonsuperuser account. A valid signup signs the user in. Duplicate usernames, invalid passwords, mismatched confirmation, and unsupported roles return form errors. Requests cannot grant groups or privileges. |
| FR-02 | As a member I can log in and end my session. | Valid credentials open my workspace. Invalid credentials leave me signed out. Logout requires a valid POST and CSRF token. |
| FR-03 | As a member I can use my authorized workspace. | Guests are sent to login. The dashboard router uses the stored role. Direct access to the other role's dashboard returns 403. Course authoring and preview requests look up the course by instructor, then look up lessons within that course. Student lesson reads require their own enrollment in the published parent course. |
| FR-04 | As an instructor I can create and edit my courses. | Each course has one instructor owner. Only its owner or a permitted administrator can manage it. An unused draft can be deleted. |
| FR-05 | As an instructor I can publish or withdraw a course. | Courses start in draft. Publication requires at least one complete lesson. Drafts stay out of the catalog. Withdrawal closes student content access while retaining progress, attempts and scores. Republishing restores access. |
| FR-06 | As an instructor I can write text lessons and link a video. | A lesson requires a title and text. An optional valid HTTP(S) video URL opens as an external link. |
| FR-07 | As an instructor I can arrange lessons. | The saved order appears consistently in both views. Reject duplicate, missing, or foreign lesson IDs without changing the existing order. |
| FR-08 | As a visitor I can find a published course. | Search title or summary, filter by category, and combine both. Overview pages may show syllabus titles. Private lesson content remains behind enrollment checks. |
| FR-09 | As a student I can enroll for free. | A student can enroll in a published course without payment. Repeated enrollment produces a single record. |
| FR-10 | As a student I can read the lessons in my courses. | Check student role, enrollment, course publication and lesson membership on every content request. Instructors may preview their own lessons. |
| FR-11 | As a student I can track completed lessons. | Marking one of four lessons complete shows 1 of 4 and 25%. Repeating the action does not increase the count. Reordering preserves completions. |
| FR-12 | As an instructor I can author multiple quizzes for one course. | Each quiz has its own questions and release action. Release requires at least one question, at least two nonblank choices per question and exactly one correct choice per question. Released questions, choices, order and keys are immutable, including through Admin. A new quiz can be created in the same course. |
| FR-13 | As an enrolled student I can submit a quiz and receive a server-graded score. | Show only released quizzes in a published enrolled course. Student forms contain no answer keys. Validate exactly one eligible choice for every question. Invalid submissions save nothing. Save valid attempt and answers atomically. |
| FR-14 | As a student I can retake each quiz and see my best score on that quiz. | Allow unlimited deliberate attempts. Resending the same submission creates one attempt. Scores of 1/3 then 3/3 on Quiz A and 0/2 on Quiz B display bests of 3/3 and 0/2 separately. |
| FR-15 | As a student I can resume learning and review results. | My dashboard shows my courses, availability, progress, and attempt histories grouped by quiz. Distinguish no attempt from a zero score. |
| FR-16 | As an instructor I can review my classes. | My dashboard lists my courses. Rosters include all enrolled students, even with no activity, with progress and per-quiz results. Other instructors cannot retrieve the roster. |
| FR-17 | As an administrator I can manage accounts and inspect learning records. | Use Django Admin and model permissions. Staff can access permitted models. Deactivate accounts with history. Preserve submissions and progress, and apply the same publication and release invariants to admin writes. |

## Permission matrix

| Capability | Visitor | Student | Instructor | Administrator |
|---|---|---|---|---|
| Public signup, login, published catalog | Yes | Catalog | Catalog | Catalog |
| Student workspace, enroll, complete lessons, submit quizzes | — | Own account and eligible courses | — | Requires the relevant learning role for learner-facing actions |
| Instructor workspace, draft previews, publish content and release quizzes | — | — | Own courses | Admin model permissions and release rules |
| View progress and results | — | Own records | Own classes | Admin read permissions |
| Manage accounts or privileges | — | — | — | Authorized Django Admin users |

## Non-functional requirements

| ID | Acceptance check |
|---|---|
| NFR-01 | Use hashed passwords, password validation, CSRF, escaped user text, safe redirects, and server authorization. No secrets or correct answers appear in public pages or version control. |
| NFR-02 | Enforce row uniqueness and score bounds in the database. Scope foreign-object lookups and validate cross-table rules before writes. Atomic operations preserve history on failure or retry. |
| NFR-03 | Provide responsive navigation, readable forms, visible keyboard focus, associated labels, and text errors. Core actions work with JavaScript disabled. |
| NFR-04 | Paginate growing catalog and roster lists. Check dashboard queries against larger rosters to catch per-student query growth. |
| NFR-05 | Keep four domain apps, meaningful migration files, simple forms and views, reproducible setup and automated tests through Django's standard runner. |
| NFR-06 | Use SQLite locally. Ignore local database files and sidecars, secrets, caches, and the virtual environment. |
 
## End-to-end acceptance

1. An instructor registers, prepares a draft course with ordered lessons, releases two separate quizzes, and publishes the course.
2. A student registers, finds that course, enrolls for free, completes a lesson, and makes several attempts across both quizzes.
3. Both dashboards agree about completed lessons and the best score for each quiz. A second student has independent results. A second instructor cannot see the class.
4. Withdrawing and republishing the course preserves all recorded work. The instructor can issue new questions in a new quiz while earlier attempts retain their meaning.

## Phase 3 review

- Instructor course forms assign the authenticated owner and create drafts. Publishing requires a valid lesson. Published courses and their last lessons must be withdrawn before deletion. Draft deletion includes its lessons after confirmation.
- Reordering accepts a complete set of course lesson IDs and a unique rank for each. Invalid input or a failed database write leaves prior positions intact.
- The catalog lists nine courses per page in newest-first order. Search and category remain selected across pages. Visitors and signed-in students can read public summaries and syllabus titles. Public catalog pages expose syllabus titles. Private content is available through owner preview, authorized Admin screens and the enrolled student reader.
- Course and lesson tests cover the ordinary workflows, foreign IDs, CSRF, model constraints, publication, withdrawal, deletion, search, pagination and private content boundaries.

## Phase 4 acceptance

- Submitting enrollment or completion twice preserves the first timestamp. A guest can log in from a course overview and return to it to enroll. A student cannot read or complete a lesson from another course or student account.
- The student dashboard combines course availability with current progress. Total enrolled includes withdrawn and unstarted courses. In progress counts courses with some but fewer than all lessons complete. Completed counts courses with at least one lesson and all lessons complete. Withdrawal retains these figures.
- Resume opens the first incomplete lesson in the saved order. After all lessons are complete, resume shows the review syllabus. Adding a lesson reopens a completed course. Zero lessons produces 0% and a zero denominator is never divided.
- Rosters include zero-progress students, enrollment dates and progress. Courses with enrollment history, lessons with completions and associated user roles are protected through instructor and Admin workflows. Staff with add permission can create valid history records and view existing ones. The recorded entries are read-only.

## Requirement-to-test mapping

NFR-03 is supported by native navigation disclosures, labeled role and answer controls, responsive tables and keyboard focus rules in [the design system](DESIGN_SYSTEM.md). The courses.test_navigation.NavigationTests suite covers public preview privacy, role-aware navigation and template state. The existing reader, authoring, grading and history tests exercise the redesigned templates through their original URLs.

Class names below refer to the tests.py module in the named app. Django's full test command runs every listed class.

| Requirement IDs | Automated coverage |
|---|---|
| FR-01, FR-02, FR-03 | accounts.RegistrationTests and SessionAndDashboardTests, plus the authorization tests in each domain app |
| FR-04, FR-05 | courses.AuthoringTests and AdminTests, learning.ReaderTests and HistoryTests, assessments.ResultsTests for withdrawal and historical results |
| FR-06, FR-07, FR-08 | courses.LessonTests and CatalogTests |
| FR-09, FR-10, FR-11 | learning.EnrollmentTests, ReaderTests and ReportingTests |
| FR-12 | assessments.AuthoringTests checks multiple quizzes, ownership, ordering, valid release, key uniqueness, preview and frozen content |
| FR-13 | assessments.GradingTests checks eligible access, public form fields, answer validation, score calculation, CSRF and rollback |
| FR-14 | assessments.GradingTests, ResultsTests and ConcurrentSubmissionTests cover deliberate retakes, independent bests and two simultaneous clients replaying a token |
| FR-15, FR-16 | learning.ReportingTests and assessments.ResultsTests cover data isolation, progress, dashboards, result history and gradebook queries |
| FR-17 | courses.AdminTests, learning.HistoryTests and assessments.ResultsTests cover admin validation, immutable content and protected history |

Review is a read-only POST step. Confirmation saves the attempt and all answers together. A released quiz with zero correct answers on a student's attempt displays a numerical zero. An enrolled student who has never submitted that quiz displays as Not attempted.

## Final integration evidence

courses.test_seed_demo.DemoSeedTests verifies exact demo content counts, valid keys, repeat-run row equality, account conflicts, unchanged existing passwords, changed demo passwords, retained withdrawal and a full enrollment-to-result journey. Existing role, CSRF, authoring, reader, scoring, query-count and concurrency tests remain in the full suite. The demo guide records how to demonstrate each journey using the generated accounts.

## Release configuration verification

config.test_settings.ReleaseSettingsTests covers missing production inputs, weak or insecure configuration, database placement outside public static storage, secure transport headers and cookies, explicit proxy trust and the local development entry point. The six tests join the existing 101 application tests. A fresh downloaded virtual environment and isolated SQLite database exercise dependency setup, migrations, collection of static files and production request behavior.
