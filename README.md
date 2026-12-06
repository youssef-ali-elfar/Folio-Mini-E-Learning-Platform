# Mini E-Learning

University Hard Project No. 29 · Five-person team · 15 marks

Mini E-Learning is a server-rendered Django LMS for students and instructors. Students and instructors can register, sign in and use role-specific dashboards. Instructors can manage courses and ordered lessons, preview private content, and publish a syllabus. Visitors can browse, search and filter the public catalog. Students can enroll for free, read lessons, mark them complete and resume from their dashboard. Instructors can review enrollment and progress on each course roster. Instructors can release multiple quizzes per course. Students can review their selections, submit, inspect results and retake each quiz. Gradebooks report each learner's best score separately for each quiz. Django Admin supports accounts, content and learning history.

## Folio interface

The public landing page at / introduces Mini E-Learning and previews up to three published courses. Signed-in visitors keep their dashboard redirect. The catalog remains at /courses/. Students have direct navigation to course progress and quiz results. Instructors can open /instructor/gradebooks/ to browse the gradebooks for their own courses.

The shared templates, local illustrations and responsive layouts are described in [the design system](docs/DESIGN_SYSTEM.md). [Demo screenshots](docs/screenshots/) show the interface using an isolated fixture database.

## Run the existing workspace

Open PowerShell in `D:\Mini-E-Learning`. The current workspace already has the virtual environment, a local signing key, and an initialized SQLite database.

~~~powershell
.\.venv\Scripts\python.exe manage.py runserver
~~~

Open [the local application](http://127.0.0.1:8000/). Choose **Create account**, select Student or Instructor, and register. Successful registration signs you in and opens the matching dashboard. Use **Log out** to return to login. To stop the development server, press Ctrl+C.

## Windows setup for each team member

Each of the five team members should use a separate project copy and local environment. Python 3.12.0 was used for the release rehearsal. Open PowerShell at the project root. The existing workspace already has .venv; create it only for a new copy.

~~~powershell
Set-Location D:\Mini-E-Learning
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
~~~

Choose development for the local HTTP demonstration. If the shell was previously used for production, clear the production database override before running migrations.

~~~powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings_development"
Remove-Item Env:DJANGO_DATABASE_PATH -ErrorAction SilentlyContinue
Remove-Item Env:DJANGO_DEBUG -ErrorAction SilentlyContinue
~~~

Generate the private local signing key once in a new project copy. This preserves any existing key. The application also accepts DJANGO_SECRET_KEY from the process environment. It does not automatically read .env files.

~~~powershell
if (-not (Test-Path -LiteralPath .local/secret-key)) {
    .\.venv\Scripts\python.exe -c "from pathlib import Path; from secrets import token_urlsafe; p=Path('.local/secret-key'); p.parent.mkdir(exist_ok=True); f=p.open('x', encoding='utf-8'); f.write(token_urlsafe(64)); f.close()"
}
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
~~~

Open http://127.0.0.1:8000/. The seed command prints the private credentials file location. Keep credentials, signing keys, .venv and SQLite files local. Each team member uses their own generated passwords. Migrations are included with the source and must be applied to a new database. Preserve the local key across restarts.

Existing commands using config.settings still load development settings. Production uses config.settings_production and requires explicit configuration. See [deployment preparation](docs/DEPLOYMENT.md) and [the release checklist](docs/RELEASE_CHECKLIST.md).

## Verify the project

~~~powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py showmigrations
~~~

Django creates an isolated test database. The tests exercise real URLs, session state, form errors, role boundaries, public privilege fields, admin forms, CSRF, scoped lesson access, duplicate requests, history retention and report query counts.

## Administration and demonstration

Create a local administrator only when needed. Django prompts for credentials.

~~~powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
~~~

Open [Django Admin](http://127.0.0.1:8000/admin/). Staff status and model permissions govern administrative access independently of the learning role.

For a short demo, register a student and visit `/instructor/` while signed in. The server returns 403. Log out, create an instructor, and open `/instructor/`. The instructor sees a teaching workspace. Choose **Create course**, save a draft, and add two lessons. Swap their positions and save the order. Preview the lesson text, then publish the course. Open [Browse courses](http://127.0.0.1:8000/courses/) in a signed-out window, search for a word in the summary and filter by category. The public detail shows the ordered titles. In a separate browser session, sign in as a student and choose **Enroll now** on the course details. Mark one of two lessons complete and check for 50% on the student dashboard. In the instructor session open **View students** and compare that student's result. Withdraw the course and confirm that the student dashboard retains its progress with an Unavailable label. Republish and continue from the first incomplete lesson.

## Project guide

- [Requirements and acceptance criteria](docs/REQUIREMENTS.md)
- [Database ERD and constraints](docs/ERD.md)
- [Architecture and routes](docs/ARCHITECTURE.md)
- [Team assignments and roadmap](docs/ROADMAP.md)
- [Contributor instructions](AGENTS.md)

## Try the quiz workflow

1. On the instructor dashboard, open **Manage quizzes** for a course. Create a quiz and add a question. Enter one choice per line, choose the correct line number, and set the question position.
2. Use **Preview quiz** to check the key. Release the assessment when ready. Create another quiz for future changes. The course must also be published for students to take it.
3. Sign in as an enrolled student, open **Take quiz** on the dashboard, choose answers and select **Review answers**. Change a selection or confirm the submission. Both steps work with JavaScript disabled.
4. Review the score, submitted choices and correct answers. Use **Retake quiz** for another attempt. Compare the student's history with the instructor's gradebook. A withdrawn course retains prior results and closes quiz taking.
5. To run just the new coverage, use the project interpreter with `manage.py test assessments`. Run the full suite before handover.

## Demo data and final rehearsal

Run the additive demo command using the existing environment.

~~~powershell
.\.venv\Scripts\python.exe manage.py seed_demo
~~~

It creates three instructors, ten students, six published courses, thirty lessons and twelve released quizzes using the application's existing authoring, release and grading services. A repeat preserves rows and passwords. It prints the path to a private JSON manifest under .local containing the generated credentials. Keep that file for repeat runs. If a reserved demo username already belongs to an unrecognized account, the command stops before modifying that account. The manifest name depends on the database path. Keep the database and its matching manifest together at that path for repeat runs.

For the presentation, use [the complete demo guide](docs/DEMO_GUIDE.md). It covers enrollment, learning, retakes, gradebooks, permissions and withdrawal. Run the full test suite with the verification commands above. The targeted command is manage.py test courses.test_seed_demo. The pinned dependencies were checked against the existing virtual environment, and the final rehearsal used a new isolated SQLite database. No schema changes are needed for Phase 7.

Development serves local HTTP and reports five deployment warnings. The production profile resolves those transport and DEBUG findings and retains two documented HSTS advisories for domain-owner review. Phase 8 downloaded all pinned requirements into a new isolated virtual environment after approval. Both environments passed 107 tests. A clean production-settings rehearsal migrated a new SQLite file, collected static assets and checked secure authentication, CSRF and all nine integrity triggers. The existing database file remained identical. Public hosting still needs approval and the infrastructure checks in DEPLOYMENT.md.
