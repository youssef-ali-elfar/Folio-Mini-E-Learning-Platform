# Roadmap and review gates

## Delivery phases

| Phase | Deliverables | Review gate |
|---|---|---|
| 1 · Planning | Scope, four app boundaries, requirements, ERD, workflow and testing plan. | Approved with public student/instructor signup, multiple quizzes, free enrollment, unlimited deliberate retakes and preserved history. |
| 2 · Foundation | Repository hygiene, config, app scaffolds, custom user and initial migration, admin integration, registration, sessions, dashboards, shared layout, CSS and tests. | Confirm the custom user before the first migration. Run Django checks, migration drift check and tests. Review the foundation before starting Phase 3. |
| 3 · Courses and lessons | Instructor-owned course CRUD, draft/published lifecycle, text lessons with optional video links, stable ordering, searchable and filterable public catalog. | A second instructor cannot edit the course. Only published courses appear in the catalog. Reorder operations preserve lesson IDs. |
| 4 · Enrollment and progress | Free enrollment, scoped lesson access, idempotent completion, student progress and instructor roster. | Two students retain independent progress. Repeated requests create one record. Withdrawal and republication preserve work. |
| 5 · Assessments | Multiple quizzes per course, draft authoring, immutable release, validated grading, unlimited deliberate attempts and both dashboards' per-quiz reports. | Release two quizzes in one course. Retake one and verify its best score changes independently. Reject invalid submissions without partial writes. Check answer-key privacy and history protection in instructor and admin views. |
| 6 · Professional UI redesign | Public landing page, shared workspace shell, responsive page redesign, navigation tests, screenshots and design documentation. | Verify the existing suite, role-scoped navigation and layouts on four viewport sizes. |

## Five-person ownership

| Student | Ownership | Integration duty |
|---|---|---|
| 1 | Configuration, authentication, custom user, security settings and admin | Review enrollment access checks with Student 3. |
| 2 | Course and lesson models, publication, ordering and catalog | Agree on course membership and publication contracts with Students 3 and 4. |
| 3 | Enrollment, completion, student workspace, roster and reports | Integrate Student 4's per-quiz result query and verify independent progress. |
| 4 | Quiz authoring, release, grading and attempts | Verify immutable release, atomic submissions and stable historical results. |
| 5 | Templates, responsive CSS, accessibility and integration demo | Pair with feature owners and verify complete student and instructor journeys. |

Each owner writes feature tests. Review model contracts together before generating a new domain migration. Use peer-reviewed branches when the team authorizes version-control actions.

## Verification strategy

Phase 2 uses Django TestCase and the Django client for signup, passwords, login/logout, CSRF, redirects, role segregation, database validation, privilege-field rejection and custom admin forms. Later phases add scoped object-access tests, database uniqueness tests, retry and rollback cases, disclosure checks on rendered quiz forms, and integration tests for both roles. Use TransactionTestCase when a test needs actual commit behavior.

SQLite write contention is a consideration for ordering and repeated submissions. Keep transactions short and test constraints against repeated writes. Preserve history during course withdrawal and release changes. Exercise admin operations as well as instructor and student endpoints. Test mobile and desktop layouts with a keyboard during integration.

## Phase 3 delivery

Course and lesson authoring, the public catalog, dashboard integration and Admin validation are implemented. The additive courses.0001_initial migration depends on the configured user model and preserves Phase 2 accounts. The browser review should cover a two-lesson reorder, instructor-only preview, catalog filtering, withdrawal, and access from a second account. Phase 4 approval followed the Phase 3 review.

## Phase 4 delivery

Free student enrollment, the protected lesson reader, completion tracking, dashboard reports and instructor rosters are implemented. The additive learning migration depends on courses and the configured user model. Enrollment and completion history are protected in instructor workflows and Django Admin.

The review walkthrough compares the same student's counts on both dashboards, checks repeat submissions, verifies resume behavior after a syllabus edit and tests withdrawal and republication. Phase 5 followed approval of the learning workflow.

## Phase 5 delivery

The five assessment models, instructor builder, release validation, student quiz and confirmation, transactional grading, result history and per-quiz gradebooks are implemented. The review includes concurrent replay against a file-backed SQLite test database, server-side answer validation, results after withdrawal and the full regression suite.

The approved Phase 6 brief prioritized the professional UI redesign.

## Phase 6 delivery

The Folio landing page, subject illustrations, role-specific workspaces, course metrics and mobile syllabus share a local design system. The instructor gradebook index is scoped to the signed-in instructor. NavigationTests covers the public root, published previews, role selection, dashboard redirects and gradebook ownership.

Recommended Phase 7 work is a clean-checkout rehearsal, a five-person demonstration and final handover after approval.

## Phase 7 delivery

The approved final phase adds demo content, an idempotent seed_demo command, seed regression tests and the complete demo guide. The rehearsal checks both roles, enrollment, progress, grading, retries, result access and withdrawal. The dataset is additive and credentials live under the ignored .local directory. Stop here for review before any further project work.

## Phase 8 delivery

The 101-test baseline passed. After approved PyPI downloads, both the existing environment and a new Python 3.12 virtual environment passed all 107 tests. The clean SQLite rehearsal applied every migration, retained nine integrity triggers, collected static files and exercised secure authentication and CSRF. Development and production settings are separate. The deployment guide and checklist record the two remaining HSTS advisories and infrastructure approvals. Stop after Phase 8 for review.
