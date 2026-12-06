# Database design

Phase 2 created the custom User and Django's framework tables. Phase 3 added Course and Lesson in courses.0001_initial. Phase 4 added Enrollment and LessonProgress in learning.0001_initial. Phase 5 created Quiz, Question, Choice, QuizAttempt and QuizAnswer in assessments.0001_initial. All ten domain entities are implemented. The model names indicate ownership and cardinality. Every entity has a primary key.

~~~mermaid
erDiagram
    USER ||--o{ COURSE : teaches
    USER ||--o{ ENROLLMENT : holds
    COURSE ||--o{ LESSON : contains
    COURSE ||--o{ ENROLLMENT : receives
    COURSE ||--o{ QUIZ : offers
    ENROLLMENT ||--o{ LESSON_PROGRESS : records
    LESSON ||--o{ LESSON_PROGRESS : tracks
    QUIZ ||--o{ QUESTION : contains
    QUESTION ||--o{ CHOICE : offers
    ENROLLMENT ||--o{ QUIZ_ATTEMPT : makes
    QUIZ ||--o{ QUIZ_ATTEMPT : assesses
    QUIZ_ATTEMPT ||--|{ QUIZ_ANSWER : stores
    QUESTION ||--o{ QUIZ_ANSWER : answers
    CHOICE ||--o{ QUIZ_ANSWER : selects
~~~

## Data dictionary

| Entity and app | Fields | Key rules |
|---|---|---|
| User · accounts | AbstractUser identity, unique username, hashed password, groups, permissions, staff/active flags, date joined, role | Learning role is student or instructor, enforced by choices and a database check. Default student. Staff and superuser flags govern administration. |
| Course · courses | instructor FK, title, summary, category, status, created_at, updated_at | One instructor owner. Start in draft. Validate required content before publishing. Index catalog status and category. |
| Lesson · courses | course FK, title, body, optional video_url, position | Positive position unique per course. Require title and text. Allow only HTTP(S) video links. |
| Enrollment · learning | student FK, course FK, enrolled_at | Unique student/course pair. Check student role and course publication at creation. |
| LessonProgress · learning | enrollment FK, lesson FK, completed_at | Unique enrollment/lesson pair. The lesson must belong to the enrollment's course. A row denotes completion. |
| Quiz · assessments | course FK, title, instructions, released_at (nullable) | Many quizzes may reference a course. Each has its own release state and history. A null release date indicates a draft. |
| Question · assessments | quiz FK, prompt, position | Positive position unique per quiz. Require a nonblank prompt. |
| Choice · assessments | question FK, text, position, is_correct | Positive position unique per question. Conditional uniqueness on question for correct choices enforces at most one key. Validate at least two nonblank choices and one key at release. |
| QuizAttempt · assessments | enrollment FK, quiz FK, submission_token, correct_count, question_count, submitted_at | Unique submission token, indexed enrollment/quiz pair. Multiple attempts per pair. Positive question count and correct count between zero and question count. |
| QuizAnswer · assessments | attempt FK, question FK, selected_choice FK | Unique attempt/question pair. The selected choice belongs to that question and the question belongs to the attempted quiz. |

## Integrity over time

- The User references on Course and Enrollment use the same user table. Role eligibility and cross-table course membership require application-level validation. Use database constraints for foreign keys, allowed status values, positive positions, uniqueness, and score bounds.
- Release validates the full quiz and freezes its question set, order, choices and keys. Block additions, edits, reordering, removal, and return to draft through both instructor and Admin write paths. An instructor can create another quiz under the same course.
- Submission saves the attempt and one answer per question together. Bind each fresh submission token to the student enrollment and quiz. A repeated submission of an accepted token returns the existing result to its owner. A deliberate retake receives a fresh token.
- Group results by enrollment and quiz. Since each released quiz has a fixed denominator and equal-weight questions, the largest correct count in that group gives its best score. Show an empty attempt history separately from zero correct answers.
- Calculate progress from the count of completed lessons and the current syllabus size. Adding a lesson changes the denominator. Reordering keeps lesson IDs stable. An empty syllabus displays 0 of 0.
- Withdrawal changes visibility and keeps records. Protect referenced users, courses, lessons, enrollments and assessment content against destructive deletion. Deactivate accounts with history. Permit deletion of unused drafts or draft children where no preserved record depends on them.

## Implemented course and lesson schema

Course titles and lesson titles allow 160 characters. Course summaries allow 2,000 characters. A course belongs to one instructor through a protected foreign key. Status and category have database checks. The catalog uses a composite index on status and category. The five initial categories are Technology, Science, Business, Humanities and Design.

Lesson stores text in body, an optional HTTP(S) video URL up to 500 characters, and a positive integer position. The database rejects zero and duplicate positions within a course. Deleting an eligible draft removes its lessons. Lesson deletion can leave gaps in stored positions. Display follows the saved order, and saving a full reorder normalizes positions to 1 through the lesson count.

## Implemented learning schema

Enrollment protects both its student and course foreign keys and records enrolled_at on creation. LessonProgress protects both its enrollment and lesson foreign keys and records completed_at on creation. The database enforces unique (student, course) and (enrollment, lesson) pairs. Creation validation checks student eligibility, publication, and lesson membership. A withdrawn course keeps existing rows. History deletion through Django is blocked, including queryset deletion. Normal model saves reject edits to saved history rows.

A completion refers to the lesson's primary key, so moving a lesson retains credit. Percentages are calculated at read time from completed and current lesson counts. Display uses whole percentages rounded down and capped at 100. Withdrawal, account deactivation and protected related rows allow the original records to remain available.

## Implemented assessment schema

The reversible SQLite migration assessments.0002_assessment_write_guards also enforces valid release and freezes released content and submitted scores on bulk updates. These database checks cover ORM operations that skip model validation. Django deletion guards and protected foreign keys handle deletion through the application and ORM.

Quiz has a course foreign key and a nullable released_at timestamp. Question and Choice positions are positive and unique within their respective parents. A conditional unique constraint permits at most one correct choice per question. Release checks the minimum question and choice counts, content and exactly one key per question. Positive unique ranks define the display order, including after draft deletions.

QuizAttempt stores the UUID from a signed submission token, an enrollment, a quiz, two integer counts and the submission time. The database enforces a unique token, a positive denominator and score bounds. QuizAnswer has one row per (attempt, question) with a protected selected choice. Application validation checks that each question, choice, quiz and enrollment belongs to the same submission. Protected foreign keys, draft-only edits and deletion guards retain the meaning of historical scores.
