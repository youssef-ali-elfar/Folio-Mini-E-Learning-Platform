# Folio demonstration guide

This guide uses the additive Phase 7 dataset in Mini E-Learning. All six demo courses are published and each has five lessons and two released five-question quizzes. Student lesson progress and quiz scores are independent.

## Prepare the local demonstration

From D:\Mini-E-Learning in PowerShell run the following commands.

~~~powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver
~~~

The command prints a private credentials file path under .local. Open that file locally to retrieve usernames and generated passwords. Keep the file off screen during the public presentation. Credentials and database files are ignored by Git. Copy only the selected password into the login form. The command creates ordinary instructor and student accounts. Administrative accounts are created separately with createsuperuser when needed.

The command uses a distinct manifest for each database path. Keep the file to support repeated runs. An existing reserved username without a matching manifest produces a clear conflict error. If a demo user's password is changed, the command preserves it and the saved original password will no longer log that account in. Reuse the current password or choose another generated demo account.

## Dataset

| Item | Seeded count |
|---|---|
| Instructors | 3 |
| Students | 10 |
| Published courses | 6 |
| Lessons | 30 |
| Released quizzes | 12 |
| Questions | 60 |
| Choices | 240 |
| Enrollments | 40 |
| Lesson completions | 96 |
| Quiz attempts | 100 |
| Submitted answers | 500 |

These are initial demo counts. Existing project records are additional. A presentation that enrolls, completes or submits work increases activity counts. Re-running seed_demo preserves those changes and withdrawn courses.

| Instructor | Courses |
|---|---|
| demo_instructor_01 | Python Problem Solving; Web Design Foundations |
| demo_instructor_02 | Practical Data Literacy; Project Planning Essentials |
| demo_instructor_03 | Academic Writing Workshop; Database Design Basics |

Students use usernames demo_student_01 through demo_student_10. Profiles have realistic display names. Passwords are random and exist only in the ignored manifest and as hashes in the database. Demo content is original explanatory text with practice and reflection prompts. Optional video links are left empty.

## Public introduction

Open http://127.0.0.1:8000/ in a signed-out window. Show the landing page and real published course previews. Open the catalog, search for Python, then select Technology. Open Python Problem Solving and show the summary and syllabus. Public details reveal lesson titles. They provide a login or enrollment action before accessing lesson text.

## Student enrollment and learning

1. Use a separate browser profile or private window to log in as demo_student_01. The student dashboard appears automatically.
2. Browse to Python Problem Solving. This student initially has no enrollment in that course, so select Enroll now.
3. Confirm the reader opens the first incomplete lesson. Read Variables and types and mark it complete. Repeating a completion leaves one record.
4. Open the student dashboard. The new enrollment displays 1 of 5 lessons and 20%. Select Continue learning to open Conditions.
5. Use Next and Previous. At a mobile width, open the syllabus disclosure and verify the current and completed lesson indicators.
6. Complete all five lessons if time permits. Continue learning then opens the course review. Other seeded course cards demonstrate partial and completed progress without requiring every presenter to repeat each lesson.

## Student quiz and retake

1. In Quizzes & results, select Python Problem Solving — Core concepts.
2. Read the five questions and select one option for each. Show the answered counter, then select Review answers.
3. On confirmation, demonstrate Change answers. Return to review and confirm submission.
4. Show the correct count, percentage, selected choices and correct answers. The best score belongs to this quiz.
5. Retake the quiz and submit a different set of choices. Verify both attempts remain in history and the best score remains the higher score.
6. Open Applied practice. Its score is tracked separately from Core concepts. Neither grade changes lesson completion.
7. Refresh the result page. The saved attempt remains the same. Automated tests also verify duplicate and concurrent submission protection.

## Instructor management and gradebook

1. In another browser session, log in as demo_instructor_01.
2. Show the teaching dashboard with two courses, lesson counts, students and quiz navigation.
3. Open Python Problem Solving and preview its text lessons. Open View students and find demo_student_01 with the same progress shown on the student dashboard.
4. Open Manage quizzes and the Core concepts gradebook. Find the student's attempt count and best score. Students without attempts remain listed.
5. Open the student's history and result. The instructor can review results in owned courses.
6. Show that a released quiz has its key available in instructor preview and its edit actions are absent. Create a new draft quiz to demonstrate an editable assessment. Add a question with at least two choices and one correct choice, preview it and release it when ready.
7. For a clean authoring demonstration, create a separate draft course, add a lesson, preview and publish. This extends the demo dataset through the ordinary application.

## Withdrawal and authorization

1. Withdraw Python Problem Solving as its owner. In the student's existing session, refresh the dashboard to see Unavailable and retained progress.
2. Try a saved lesson or quiz-taking URL. Access is denied. Open a saved result URL and confirm historical results remain visible.
3. Republish the course. Continue learning and Take quiz become available again with the original history.
4. As a student, visit /instructor/ and observe 403. As demo_instructor_02, try a copied management or gradebook URL owned by demo_instructor_01 and observe 404.
5. Sign out using the visible logout button. A bookmarked private page now sends the visitor to login.

Use /admin/ only with an authorized locally created staff account. Show the registered models, filters and read-only result history. The demo command never grants staff privileges.

## Five-person presentation handover

| Presenter | Suggested responsibility |
|---|---|
| 1 | Introduce the architecture, public catalog and authentication |
| 2 | Demonstrate course and lesson authoring |
| 3 | Demonstrate enrollment, progress and resume behavior |
| 4 | Demonstrate quiz release, grading, retakes and gradebooks |
| 5 | Demonstrate authorization, withdrawal, automated test evidence and responsive pages |

Prepare the two sessions before presenting. Choose one narrator to keep the same course and student across handovers. Re-run seed_demo when preparing, and retain the manifest. Existing activity remains available for the next rehearsal.

## Verification evidence and limits

The Phase 7 baseline ran 97 tests successfully. Four seed and integration tests were added. The final full run passed all 101 tests in 29.600 seconds. Django's check and migration drift checks passed, with no pending migrations. The isolated clean-database rehearsal applied every migration, retained all nine SQLite guards, seeded twice with identical rows, and authenticated both roles with generated credentials. Requirements include pinned Django and the exact installed transitive package versions. The existing environment passed pip check. Package download into a newly created virtual environment was not part of the rehearsal.

Phase 6 browser evidence is in screenshots/ and DESIGN_SYSTEM.md. Phase 7 changes add command-line data and verification coverage. The local development configuration reports five deployment warnings for DEBUG and HTTPS-related settings. Plan deployment settings separately if public hosting is later authorized.

A loopback HTTP review on an isolated copy of the populated database successfully followed 148 role-scoped pages and links. All 103 rows present before seeding remained identical after provisioning and verification. Running the command a second time produced identical database rows. Responsive layout evidence remains the Phase 6 four-viewport browser review; Phase 7 introduces no template or CSS changes. Physical-device and screen-reader checks remain manual.

## Phase 8 setup update

New Windows copies now have verified fresh-virtual-environment instructions in README.md. Continue to use development settings for the HTTP demonstration. Production settings are prepared separately and described in DEPLOYMENT.md. Phase 8 passed 107 tests in each environment. The original five deployment warnings remain expected under development; production resolves them and reports two documented HSTS policy advisories.
