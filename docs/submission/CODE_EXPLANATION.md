# How the actual code works

Excerpts below are copied from the inspected files. Line numbers are one-based and refer to this Phase 9 source snapshot. Read the linked function for its surrounding decorators and branches.

## The custom user and learning roles

User inherits AbstractUser and adds a role. Its database check accepts student or instructor. Staff status and model permissions separately control Django Admin. validate_role_history also blocks incompatible role changes for course owners and enrolled students.

[accounts/models.py, lines 11 to 12](../../accounts/models.py#L11)

```python
class User(AbstractUser):
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
```

## Public registration fields

RegistrationForm inherits UserCreationForm, including its password fields, hashing and validation. Its explicit model field list prevents submitted staff flags or permissions from becoming public registration fields. The role widget is a pair of native radio choices.

[accounts/forms.py, lines 7 to 12](../../accounts/forms.py#L7)

```python
class RegistrationForm(UserCreationForm):
    role = forms.ChoiceField(label="Account type", choices=Role.choices, widget=forms.RadioSelect)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "role")
```

## Registration and automatic login

The view binds POST data, retains a valid public role selected through the query string, and saves only when validation succeeds. login starts the session and the dashboard router uses the stored role. LoginView and LogoutView are wired in accounts/urls.py. The shared navigation submits logout by POST with CSRF.

[accounts/views.py, lines 16 to 23](../../accounts/views.py#L16)

```python
    initial_role = request.GET.get("role", Role.STUDENT)
    form = RegistrationForm(request.POST if request.method == "POST" else None,
                            initial={"role": initial_role if initial_role in Role.values else Role.STUDENT})
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("accounts:dashboard")
    return render(request, "accounts/register.html", {"form": form})
```

## Server role enforcement

The decorator wraps views with login_required, then raises PermissionDenied for a different stored role. Object ownership is checked separately in domain queries. A user who types a protected URL still passes these checks.

[accounts/permissions.py, lines 10 to 16](../../accounts/permissions.py#L10)

```python
        @login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.user.role != role:
                raise PermissionDenied
            return view(request, *args, **kwargs)

```

## Course ownership and forms

Course and lesson editors use an owned course lookup. CourseForm exposes title, category and summary, while the view assigns the authenticated instructor and the model starts as draft. The lesson editor fetches an existing lesson from that course's related manager, preventing a foreign nested ID.

[courses/views.py, lines 34 to 35](../../courses/views.py#L34)

```python
def owned_course(request, pk):
    return get_object_or_404(Course, pk=pk, instructor=request.user)
```

## Catalog selection

The catalog begins with published courses, then combines case-insensitive title/summary search and an optional category. The remainder of this view applies stable newest-first ordering, lesson counts and a page size of nine. The public detail view supplies titles separately from private lesson content.

[courses/views.py, lines 49 to 58](../../courses/views.py#L49)

```python
def catalog(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    courses = Course.objects.filter(status=Status.PUBLISHED).select_related("instructor")
    if query:
        courses = courses.filter(Q(title__icontains=query) | Q(summary__icontains=query))
    if category:
        courses = courses.filter(category=category)
    courses = courses.annotate(lesson_count=Count("lessons")).order_by("-created_at", "-pk")
    page = Paginator(courses, 9).get_page(request.GET.get("page"))
```

## Course publication

Course.validate_publication checks that a lesson exists, then validates its content. The publication POST view calls full_clean before saving. Returning a course to draft changes visibility while preserving its relations. can_delete also protects enrollment history and released quizzes.

[courses/models.py, lines 48 to 56](../../courses/models.py#L48)

```python
    def validate_publication(self):
        if not self.pk or not self.lessons.exists():
            raise ValidationError("Add at least one lesson before publishing.")
        for lesson in self.lessons.all():
            try:
                lesson.clean_fields(exclude={"course", "position"})
            except ValidationError as error:
                raise ValidationError(f"Review lesson {lesson.position} before publishing: "
                                      + " ".join(error.messages)) from error
```

## Validated, atomic lesson ordering

The entire reorder function is decorated with transaction.atomic. It validates the complete lesson set and a permutation of positions before writes. This excerpt shows the temporary shift that avoids unique-position collisions. SQLite immediate transactions acquire the writer lock before these checks and writes.

[courses/services.py, lines 24 to 36](../../courses/services.py#L24)

```python
    if len(ids) != len(lessons) or set(ids) != {lesson.pk for lesson in lessons}:
        raise ValidationError("The lesson list changed or contains an invalid lesson. Review the current list.")
    if sorted(ranks) != list(range(1, len(lessons) + 1)):
        raise ValidationError("Use each position from 1 to the number of lessons exactly once.")
    if not lessons:
        return

    # Move all rows clear of the final positions before swapping unique values.
    course.lessons.update(position=F("position") + max(lesson.position for lesson in lessons))
    rank_by_id = dict(zip(ids, ranks))
    for lesson in lessons:
        lesson.position = rank_by_id[lesson.pk]
    course.lessons.bulk_update(lessons, ["position"])
```

## Enrollment and repeat-safe completion

Enrollment joins a student to a published course and validates the student relation. Its unique student/course constraint is the final duplicate safeguard. The view runs the following lookup in an atomic POST handler after checking session role and published state. Completion similarly uses a unique enrollment/lesson pair and get_or_create.

[learning/views.py, lines 56 to 58](../../learning/views.py#L56)

```python
    enrollment, created = Enrollment.objects.get_or_create(student=request.user, course=course)
    messages.success(request, "You are now enrolled." if created else "You are already enrolled.")
    return redirect("learning:resume", pk=enrollment.course_id)
```

## Scoped lesson access

The reader and completion handler begin by selecting an enrollment for the session student in a published course. The requested lesson is then fetched through enrollment.course.lessons. Public syllabus access does not grant this reader access.

[learning/views.py, lines 23 to 25](../../learning/views.py#L23)

```python
def published_enrollment(request, pk):
    return get_object_or_404(Enrollment.objects.select_related("course"), student=request.user,
                             course_id=pk, course__status=Status.PUBLISHED)
```

## Calculated progress

A completion row records completion. The percentage is calculated on reads. This function returns zero for an empty course and rounds down to an integer otherwise. An all-complete nonempty course shows 100. Resume scans the saved syllabus order for the first incomplete lesson, then opens a review page when all are complete.

[learning/models.py, lines 12 to 14](../../learning/models.py#L12)

```python
def progress_percent(completed, total):
    """Round down so only a fully completed syllabus displays 100%."""
    return min(100, completed * 100 // total) if total else 0
```

## Progress reporting without per-row lookups

enrollment_reports selects related user/course data and annotates completion and lesson counts. A correlated subquery calculates the course denominator separately from the completion join. The instructor dashboard also uses distinct aggregate counts. Query-count tests check that adding learners or courses does not produce one new query per row.

[learning/selectors.py, lines 7 to 14](../../learning/selectors.py#L7)

```python
def enrollment_reports(enrollments):
    """Count each syllabus separately so joining completions never multiplies rows."""
    totals = Lesson.objects.filter(course_id=OuterRef("course_id")).order_by().values("course_id")
    totals = totals.annotate(total=Count("pk")).values("total")
    return enrollments.select_related("course", "student").annotate(
        completed_count=Count("completions"),
        total_count=Coalesce(Subquery(totals, output_field=IntegerField()), 0),
    )
```

## Quiz release validation

release_quiz runs atomically, rejects an already released or empty quiz, and validates every question. Database constraints enforce positive unique ranks. The release update below invokes SQLite's release guard. Normal model saves, authoring views and Admin then prevent edits to released content.

[assessments/services.py, lines 20 to 27](../../assessments/services.py#L20)

```python
    for question in questions:
        choices = list(question.choices.all())
        if not question.prompt.strip() or len(choices) < 2 or any(not c.text.strip() for c in choices):
            raise ValidationError(f"Question {question.position} needs a prompt and at least two nonblank choices.")
        if sum(c.is_correct for c in choices) != 1:
            raise ValidationError(f"Select exactly one correct choice for question {question.position}.")
    # Positive, unique positions are guaranteed by the database, including after deletion.
    Quiz.objects.filter(pk=quiz.pk).update(released_at=timezone.now())
```

## Required answers and duplicate fields

AnswerForm dynamically creates a required radio TypedChoiceField for every expected question using eligible choice IDs and text. This clean method rejects unexpected fields and repeated values. Client score/count metadata can be present, but it is never used in server grading.

[assessments/forms.py, lines 43 to 51](../../assessments/forms.py#L43)

```python
    def clean(self):
        data = super().clean()
        metadata = {"action", "token", "csrfmiddlewaretoken", "correct_count", "question_count", "score"}
        if set(self.data) - self.fields.keys() - metadata:
            raise forms.ValidationError("Unexpected answer fields were submitted.")
        for name in self.fields:
            if len(self.data.getlist(name)) > 1:
                self.add_error(name, "Submit exactly one choice.")
        return data
```

## A server-issued submission token

issue_token signs the enrollment ID, quiz ID and random UUID. read_token validates the signature and both bindings before parsing the UUID. No max_age is passed, so a time limit is not configured. The taking view always rechecks current enrollment, publication, release and role.

[assessments/services.py, lines 58 to 69](../../assessments/services.py#L58)

```python
def issue_token(enrollment, quiz):
    return signing.dumps([enrollment.pk, quiz.pk, uuid4().hex], salt=TOKEN_SALT)


def read_token(token, enrollment, quiz):
    try:
        owner, assessment, nonce = signing.loads(token, salt=TOKEN_SALT)
        if (owner, assessment) != (enrollment.pk, quiz.pk):
            raise ValueError
        return UUID(nonce)
    except (signing.BadSignature, ValueError, TypeError) as error:
        raise ValidationError("This form is invalid. Reopen the quiz to start an attempt.") from error
```

## Returning the original result

The POST taking view runs inside atomic_on_post, which uses a transaction for mutations. After binding the token it returns an existing attempt for that enrollment and quiz. A fresh GET issues a new UUID for a deliberate retake. The unique submission_token column and immediate transaction also protect concurrent duplicate writers.

[assessments/views.py, lines 33 to 36](../../assessments/views.py#L33)

```python
            nonce = read_token(token, entry, quiz)
            original = entry.attempts.filter(submission_token=nonce, quiz=quiz).first()
            if original:
                return redirect("assessments:result", pk=original.pk)
```

## Server-side grading and validation

record_answers also checks for an earlier attempt, then validates that the exact question set and choice mapping match the quiz. It counts is_correct values read from the database. The transaction covers the attempt and subsequent answer insertion. A failure in bulk_create rolls the attempt back.

[assessments/services.py, lines 78 to 87](../../assessments/services.py#L78)

```python
    questions = set(quiz.questions.values_list("pk", flat=True))
    choices = list(Choice.objects.filter(pk__in=answers.values(), question__quiz=quiz))
    if set(answers) != questions or {c.question_id: c.pk for c in choices} != answers:
        raise ValidationError("Submit one eligible choice for every question.")
    attempt = QuizAttempt.objects.create(enrollment=enrollment, quiz=quiz, submission_token=nonce,
                                         correct_count=sum(c.is_correct for c in choices), question_count=len(questions))
    QuizAnswer.objects.bulk_create([
        QuizAnswer(attempt=attempt, question_id=q, selected_choice_id=c) for q, c in answers.items()
    ])
    return attempt
```

## Constraints are complementary

These Choice constraints guarantee positive distinct display positions and at most one correct key per question. Release validation adds the requirement that a key exists and there are at least two choices. Other constraints enforce enrollment uniqueness, one completion, one answer per attempted question, a positive question denominator and score bounds.

[assessments/models.py, lines 75 to 77](../../assessments/models.py#L75)

```python
            models.UniqueConstraint(fields=["question", "position"], name="choice_position_in_question"),
            models.UniqueConstraint(fields=["question"], condition=models.Q(is_correct=True), name="one_question_key"),
            models.CheckConstraint(condition=models.Q(position__gt=0), name="positive_choice_position"),
```

## SQLite guard construction

The migration uses reversible RunSQL because the guards are database-level behavior. Each trigger aborts its protected operation. Django model clean/save validation alone would not cover bulk updates. Deletion protection is separately implemented with PROTECT relations, can_delete checks and pre_delete signals.

[assessments/migrations/0002_assessment_write_guards.py, lines 5 to 11](../../assessments/migrations/0002_assessment_write_guards.py#L5)

```python
def guard(name, event, table, condition, message):
    return migrations.RunSQL(
        f"""CREATE TRIGGER {name} BEFORE {event} ON assessments_{table}
            WHEN {condition}
            BEGIN SELECT RAISE(ABORT, '{message}'); END;""",
        reverse_sql=f"DROP TRIGGER {name}",
    )
```

## Student quiz template and CSRF

The template renders bound radio choices without correctness flags. Its signed token and CSRF token survive the review step. Confirmation posts the selected IDs, and the server validates them again. Correct answers appear only in the authorized result template.

[templates/assessments/take.html, lines 6 to 11](../../templates/assessments/take.html#L6)

```html
<form method="post" id="quiz-form">{% csrf_token %}<input type="hidden" name="token" value="{{ token }}">
{{ form.non_field_errors }}
{% for field in form %}<fieldset class="quiz-question"><legend>{{ forloop.counter }}. {{ field.label }}</legend>{{ field.errors }}
{% for option in field %}<label class="quiz-option">{{ option.tag }} <span>{{ option.choice_label }}</span></label>{% endfor %}</fieldset>{% endfor %}
<button class="primary" name="action" value="review">Review answers</button></form></section></div>
<script defer src="{% static 'js/quiz.js' %}"></script>{% endblock %}
```

## JavaScript is a display enhancement

The only current application JavaScript updates the visible answer count from checked radio controls and refreshes it when the page returns from browser history. The HTML form, validation, review, submission and grading continue on the server without JavaScript.

[static/js/quiz.js, lines 1 to 8](../../static/js/quiz.js#L1)

```javascript
const quizForm = document.getElementById("quiz-form");
const answered = document.getElementById("answered");
function updateAnswered() {
    answered.textContent = quizForm.querySelectorAll('input[type="radio"]:checked').length;
}
quizForm.addEventListener("change", updateAnswered);
window.addEventListener("pageshow", updateAnswered);
updateAnswered();
```

## Local CSS design tokens

site.css defines shared color, spacing, typography and component tokens, then rules for public navigation, workspace sidebar, forms, cards, reader and tables. Breakpoints at 70, 55 and 43 rem change the layout. A prefers-reduced-motion rule removes transitions. Native details controls supply mobile menus and syllabus navigation.

[static/css/site.css, lines 2 to 12](../../static/css/site.css#L2)

```css
:root {
    color-scheme: light;
    --ink: #172b25; --forest: #164e43; --deep: #123e35; --accent: #10b981;
    --mint: #ecf8ef; --paper: #f7f6f0; --white: #fff; --muted: #50625a;
    --line: #d9dfd6; --gold: #f1d197; --danger: #8b352f; --focus: #965120;
    --s1: .5rem; --s2: 1rem; --s3: 1.5rem; --s4: 2rem; --s5: 3rem;
    --radius: 14px; --small: 8px; --shadow: 0 3px 14px rgb(22 57 40 / 5%);
    --display: Georgia, "Times New Roman", serif; --ui: "Segoe UI", system-ui, sans-serif;
    --rail: 15rem;
    font: 100%/1.55 var(--ui); color: var(--ink); background: var(--paper);
}
```

## Nine trigger responsibilities

| Trigger | Protected operation |
|---|---|
| quiz_starts_as_draft | Reject inserting a quiz with released_at already populated |
| validate_quiz_release | Reject release without a valid question/choice set |
| freeze_quiz | Reject updating a released quiz |
| freeze_question_insert | Reject adding a question to a released quiz |
| freeze_question_update | Reject updating a question under a released old or new parent |
| freeze_choice_insert | Reject adding a choice under a released question |
| freeze_choice_update | Reject updating a choice under a released old or new question |
| freeze_attempt | Reject updating an existing attempt |
| freeze_answer | Reject updating an existing submitted answer |

The definitions are in [assessments/migrations/0002_assessment_write_guards.py, lines 38 to 50](../../assessments/migrations/0002_assessment_write_guards.py#L38). SQLite is part of the approved implementation, so changing database engines would require adapting these guards. Direct raw-SQL deletion is outside the protection supplied by the ORM's deletion signals.

## Results, history and Administration

assessments/reports.py groups results by enrollment and quiz. The fixed denominator of a released quiz makes Max(correct_count) the best score. authorized_entries scopes result queries to the learner, the course owner or appropriately permitted staff. A withdrawn course closes quiz taking but keeps authorized historical results. Gradebooks start from course enrollments so learners without attempts remain listed. History pages use 20 attempts per page, while gradebooks and rosters use 25 enrollments.

assessments/admin.py uses the same release service and blocks content change/delete on a released parent. Attempts and answers cannot be added, changed or deleted through their Admin classes. learning/admin.py allows authorized creation of validated learning entries and read-only inspection afterward.

## Runtime configuration and demo generation

config/settings.py imports development settings for compatibility. The production profile requires an environment secret, explicit hosts and absolute storage paths. It enforces secure transport and cookies while leaving two HSTS policy advisories documented. settings_base.py sets AUTH_USER_MODEL and SQLite transaction_mode to IMMEDIATE. This is configuration preparation, and actual hosted TLS infrastructure remains pending.

courses/management/commands/seed_demo.py creates ordinary random-password accounts and stores their credentials in an ignored database-specific manifest. It calls append_lesson, save_question, release_quiz and record_answers. Stable initial attempt UUIDs and the existing-enrollment check preserve repeat-run data and presentation activity. The seed command is explained for demonstrators in [the existing demo guide](../DEMO_GUIDE.md). No credentials are reproduced here.

## Test evidence and boundaries

The current 107-test suite covers authentication, course permissions, catalog privacy, ordered writes and rollback, enrolled access, progress, grading and concurrency, query counts, seed repeat behavior and runtime configuration. Phase 9 executed that suite and the system/migration checks. Tests run against isolated test storage. See [PROJECT_FACTS.md](PROJECT_FACTS.md) for the measured result and the limits on claims about deployment, accessibility and earlier screenshots.
