# Academic submission checklist

The brief requests a written report, a 60-second promotional outline and an explanation video of at most ten minutes. Exact institutional file formats, report length, naming convention, upload destination and deadline have not been supplied. The report structure below is a preparation checklist for the team. Confirm the official rubric before marking it as complete.

## Written report

- [ ] Add the real project/course details, five student names and IDs, supervisor and submission date.
- [ ] State the project problem, target roles and implemented scope using PROJECT_FACTS.md.
- [ ] Include actual functional and non-functional requirements from ../REQUIREMENTS.md.
- [ ] Explain the four-app modular monolith and server-rendered request flow.
- [ ] Include the actual ten-entity ERD from ../ERD.md with a readable caption.
- [ ] Explain permissions, lifecycle rules, history and database constraints.
- [ ] Use short exact excerpts from CODE_EXPLANATION.md with source attribution.
- [ ] Include genuine screenshots with captions and distinguish earlier demo fixture values from current data.
- [ ] Report the current 107-test result and the separate recorded clean-install evidence accurately.
- [ ] Describe limitations and future infrastructure work using existing facts.
- [ ] Credit actual team contributions. The five-speaker script is a proposed allocation.
- [ ] Review all names, references, page numbers, spelling and institutional formatting.

## Videos

- [ ] Record and time the promotional video using the 60-second outline.
- [ ] Record the five-speaker explanation and keep its final exported duration at or below ten minutes.
- [ ] Demonstrate both student and instructor journeys on the running application.
- [ ] Show data, results and validation states that exist in the current instance.
- [ ] Make text, cursor movement and audio understandable at normal playback.
- [ ] Remove credential entry, secret files, key values and password-manager popups from every frame.
- [ ] Watch the exported videos and check audio, duration and playback compatibility.
- [ ] Confirm portal limits, requested formats and file names with course staff.

## Source package

- [ ] Include manage.py, requirements.txt, config, the four apps, committed migration sources, templates, static assets and project documentation.
- [ ] Include this submission pack and setup instructions.
- [ ] Exclude .venv, .local, .git, __pycache__, Python bytecode, collected staticfiles, secrets and environment files.
- [ ] Exclude all local SQLite files, their sidecars and demo credential manifests.
- [ ] Generate demo data with seed_demo after installation. Avoid packaging a private populated database.
- [ ] Inspect the actual archive contents. Git ignore rules do not automatically filter a manually created archive.
- [ ] Confirm no credentials appear in docs, screenshots, videos, logs or source excerpts.
- [ ] Extract the final archive into a separate local directory and follow its README.
- [ ] Obtain separate approval for Git commits, pushes, external uploads or deployment.

## Clean Windows setup for the recipient

Run these steps in an extracted source copy using Python 3.12. The original project workspace already contains its environment and data. Keep the recipient copy separate. Dependency installation may need network access and approval from the machine owner.

~~~powershell
Set-Location D:\Mini-E-Learning-Submission
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
$env:DJANGO_SETTINGS_MODULE = "config.settings_development"
Remove-Item Env:DJANGO_DATABASE_PATH -ErrorAction SilentlyContinue
Remove-Item Env:DJANGO_DEBUG -ErrorAction SilentlyContinue
if (-not (Test-Path -LiteralPath .local/secret-key)) {
    .\.venv\Scripts\python.exe -c "from pathlib import Path; from secrets import token_urlsafe; p=Path('.local/secret-key'); p.parent.mkdir(exist_ok=True); f=p.open('x', encoding='utf-8'); f.write(token_urlsafe(64)); f.close()"
}
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
~~~

The example extraction path is for the recipient. During Phase 9 preparation, work remains inside D:\Mini-E-Learning. Keep each local signing key stable between restarts. The application reads DJANGO_SECRET_KEY if supplied in the shell before considering the local key file. It does not read .env files automatically. Use the command's printed local manifest path privately to retrieve generated account details. Open http://127.0.0.1:8000/. [Full Windows instructions](../../README.md)

## Verification recorded during Phase 9

- [x] Inspect actual source, settings, migrations and documentation.
- [x] Run manage.py check successfully with no issues.
- [x] Run manage.py makemigrations --check --dry-run with no changes detected.
- [x] Run manage.py migrate --check with no pending migrations.
- [x] Execute the full suite successfully with 107 tests in 38.241 seconds.
- [x] Use code excerpts copied from actual source with file and line references.

The commands use .\.venv\Scripts\python.exe. Application code and existing data are outside this phase's editing scope.

## Before handing in

- [ ] Re-run the verification commands against the final extracted package.
- [ ] Check database preservation and ensure earlier local records have not entered the archive.
- [ ] Test registration, login, logout, enrollment, completion, a retake and instructor reporting.
- [ ] Confirm direct student/instructor URL restrictions.
- [ ] Check the course withdrawal/republication demonstration and saved result access.
- [ ] Review mobile, keyboard and visible error states.
- [ ] State that physical-device, screen-reader and real public-host validation remain manual.
- [ ] Review the two production HSTS advisories in ../DEPLOYMENT.md.
- [ ] Replace institutional placeholders with confirmed information.
- [ ] Obtain team review of the written report, recordings and final archive.

This phase prepares documentation. The finished report, recordings, package archive and external upload still need team action and review.
