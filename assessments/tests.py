import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import Role
from courses.models import Category, Course, Lesson, Status
from learning.models import Enrollment
from .models import Choice, Question, Quiz, QuizAnswer, QuizAttempt
from .services import release_quiz


def url(name, *args):
    return reverse(f"assessments:{name}", args=args)


def make_course(owner, title):
    course = Course.objects.create(instructor=owner, title=title, summary="Course summary", category=Category.DESIGN)
    Lesson.objects.create(course=course, position=1, title="Introduction", body="Lesson text")
    course.status = Status.PUBLISHED
    course.save()
    return course


def make_question(quiz, position):
    question = Question.objects.create(quiz=quiz, prompt=f"Question {position}?", position=position)
    Choice.objects.create(question=question, position=1, text=f"Option A-{position}", is_correct=True)
    Choice.objects.create(question=question, position=2, text=f"Option B-{position}")
    return question


class AssessmentCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("teacher", role=Role.INSTRUCTOR)
        cls.other = users.create_user("other-teacher", role=Role.INSTRUCTOR)
        cls.student = users.create_user("learner")
        cls.peer = users.create_user("classmate")
        cls.course = make_course(cls.owner, "Design")
        cls.entry = Enrollment.objects.create(student=cls.student, course=cls.course)
        cls.quiz = Quiz.objects.create(course=cls.course, title="Design quiz", instructions="Choose one answer.")
        cls.q1 = make_question(cls.quiz, 1)
        cls.q2 = make_question(cls.quiz, 2)

    def take(self, quiz=None):
        return url("take", (quiz or self.quiz).pk)

    def answers(self, first=1, second=2):
        return {f"q_{self.q1.pk}": self.q1.choices.get(position=first).pk,
                f"q_{self.q2.pk}": self.q2.choices.get(position=second).pk}

    def payload(self, first=1, second=2):
        token = self.client.get(self.take()).context["token"]
        return {**self.answers(first, second), "token": token, "action": "submit"}


class AuthoringTests(AssessmentCase):
    def setUp(self):
        self.client.force_login(self.owner)

    def test_multiple_quizzes_and_edit_unused_drafts(self):
        response = self.client.post(url("create", self.course.pk), {"title": "Second quiz", "instructions": "Read."})
        second = Quiz.objects.get(title="Second quiz")
        self.assertRedirects(response, url("builder", second.pk))
        self.assertEqual(self.course.quizzes.count(), 2)
        self.client.post(url("edit", second.pk), {"title": "New title", "instructions": ""})
        self.assertContains(self.client.get(url("manage", self.course.pk)), "New title")
        self.client.post(url("delete", second.pk))
        self.assertFalse(Quiz.objects.filter(pk=second.pk).exists())

    def test_question_choice_edit_order_and_preview(self):
        data = {"prompt": "New prompt", "position": 1, "options": "First\nSecond\nThird", "key": 3}
        self.client.post(url("question_create", self.quiz.pk), data)
        question = self.quiz.questions.get(prompt="New prompt")
        self.assertEqual(list(self.quiz.questions.values_list("pk", flat=True)), [question.pk, self.q1.pk, self.q2.pk])
        self.assertEqual(question.choices.get(is_correct=True).text, "Third")
        self.client.post(url("question_edit", self.quiz.pk, question.pk), {**data, "position": 3, "key": 2})
        self.assertEqual(self.quiz.questions.last().pk, question.pk)
        self.assertEqual(question.choices.get(is_correct=True).text, "Second")
        self.assertContains(self.client.get(url("preview", self.quiz.pk)), "Correct answer")
        self.client.post(url("question_delete", self.quiz.pk, question.pk))
        self.assertEqual(self.quiz.questions.count(), 2)

    def test_owner_and_role_restrictions(self):
        paths = [url("manage", self.course.pk), url("create", self.course.pk), url("edit", self.quiz.pk),
                 url("builder", self.quiz.pk), url("preview", self.quiz.pk), url("delete", self.quiz.pk),
                 url("question_edit", self.quiz.pk, self.q1.pk), url("question_create", self.quiz.pk)]
        for user, status in [(self.student, 403), (self.other, 404)]:
            self.client.force_login(user)
            for path in paths:
                self.assertEqual(self.client.get(path).status_code, status)
            self.assertEqual(self.client.post(url("release", self.quiz.pk)).status_code, status)
        self.assertIsNone(Quiz.objects.get(pk=self.quiz.pk).released_at)

    def test_foreign_question_and_invalid_position(self):
        other = Quiz.objects.create(course=self.course, title="Separate")
        self.assertEqual(self.client.post(url("question_delete", other.pk, self.q1.pk)).status_code, 404)
        data = {"prompt": "Bad", "position": 20, "options": "One\nTwo", "key": 1}
        self.assertContains(self.client.post(url("question_edit", self.quiz.pk, self.q1.pk), data), "Position must")
        self.assertContains(self.client.post(url("question_edit", self.quiz.pk, self.q1.pk),
                                             {**data, "key": 3}), "Select a choice number")
        self.q1.refresh_from_db()
        self.assertEqual(self.q1.prompt, "Question 1?")

    def test_invalid_release_requires_questions_choices_and_one_key(self):
        draft = Quiz.objects.create(course=self.course, title="Empty")
        with self.assertRaises(ValidationError):
            release_quiz(draft)
        q = Question.objects.create(quiz=draft, prompt="Pick", position=1)
        Choice.objects.create(question=q, text="A", position=1)
        with self.assertRaises(ValidationError):
            release_quiz(draft)
        Choice.objects.create(question=q, text="B", position=2)
        self.assertContains(self.client.post(url("release", draft.pk), follow=True), "exactly one correct")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.q1.choices.update(is_correct=True)
        self.assertIsNone(Quiz.objects.get(pk=draft.pk).released_at)

    def test_released_content_blocks_routes_model_writes_and_deletes(self):
        self.client.post(url("release", self.quiz.pk))
        for name in ("edit", "delete", "question_create"):
            self.assertEqual(self.client.post(url(name, self.quiz.pk)).status_code, 404)
        for item in [self.quiz, self.q1, self.q1.choices.first()]:
            with self.assertRaises(ValidationError):
                item.save()
            with self.assertRaises(ProtectedError), transaction.atomic():
                item.delete()
        with self.assertRaises(ValidationError):
            make_question(self.quiz, 3)
        self.client.post(reverse("courses:withdraw", args=[self.course.pk]))
        self.assertFalse(self.course.can_delete)

    def test_csrf_and_post_only_release(self):
        self.assertEqual(self.client.get(url("release", self.quiz.pk)).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post(url("release", self.quiz.pk)).status_code, 403)

    def test_admin_release_uses_same_validation_and_rolls_back_batch(self):
        admin = get_user_model().objects.create_superuser("release-admin", password=None)
        self.client.force_login(admin)
        empty = Quiz.objects.create(course=self.course, title="Incomplete")
        path = reverse("admin:assessments_quiz_changelist")
        response = self.client.post(path, {"action": "release_selected", "_selected_action": [self.quiz.pk, empty.pk]},
                                    follow=True)
        self.assertContains(response, "Add at least one question")
        self.assertFalse(self.course.quizzes.filter(released_at__isnull=False).exists())
        self.client.post(path, {"action": "release_selected", "_selected_action": [self.quiz.pk]})
        self.quiz.refresh_from_db()
        self.assertIsNotNone(self.quiz.released_at)


class GradingTests(AssessmentCase):
    def setUp(self):
        release_quiz(self.quiz)
        self.client.force_login(self.student)

    def test_access_checks_apply_to_read_and_submit(self):
        draft = Quiz.objects.create(course=self.course, title="Private")
        for method in (self.client.get, self.client.post):
            self.assertEqual(method(self.take(draft)).status_code, 404)
        for user, status in [(self.peer, 404), (self.owner, 403)]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.take()).status_code, status)
            self.assertEqual(self.client.post(self.take()).status_code, status)
        self.client.logout()
        self.assertEqual(self.client.get(self.take()).status_code, 302)
        self.assertFalse(QuizAttempt.objects.exists())

    def test_take_and_confirmation_are_key_free_and_preserve_selection(self):
        response = self.client.get(self.take())
        data = self.payload()
        confirm = self.client.post(self.take(), {**data, "action": "review"})
        for page in (response, confirm):
            self.assertContains(page, "Option A-1")
            for marker in ("is_correct", "Correct answer", "data-correct", "correct_count"):
                self.assertNotContains(page, marker)
        self.assertContains(confirm, "Confirm and submit quiz")
        self.assertContains(self.client.post(self.take(), {**data, "action": "edit"}), "checked")
        self.assertFalse(QuizAttempt.objects.exists())

    def test_all_correct_all_incorrect_mixed_and_client_score_ignored(self):
        for a, b, score in [(1, 1, 2), (2, 2, 0), (1, 2, 1)]:
            response = self.client.post(self.take(), {**self.payload(a, b), "correct_count": 999}, follow=True)
            self.assertContains(response, f"{score * 50}%")
            row = response.context["attempt"]
            self.assertEqual((row.correct_count, row.question_count, row.answers.count()), (score, 2, 2))
        self.assertEqual(QuizAttempt.objects.count(), 3)
        self.assertContains(response, "Best on this quiz: 2/2")

    def test_malformed_submissions_leave_no_partial_records(self):
        data = self.payload()
        field = f"q_{self.q1.pk}"
        cases = [{k: v for k, v in data.items() if k != field},
                 {**data, field: [data[field], data[field]]}, {**data, "q_999999": 1},
                 {**data, field: self.q2.choices.first().pk}, {**data, field: "abc"},
                 {**data, "token": "invalid"}, {**data, "action": ["review", "submit"]}]
        for case in cases:
            self.assertEqual(self.client.post(self.take(), case).status_code, 200)
            self.assertFalse(QuizAttempt.objects.exists())
            self.assertFalse(QuizAnswer.objects.exists())

    def test_token_bound_to_enrollment_and_quiz(self):
        data = self.payload()
        Enrollment.objects.create(course=self.course, student=self.peer)
        self.client.force_login(self.peer)
        self.assertContains(self.client.post(self.take(), data), "form is invalid")
        other = Quiz.objects.create(course=self.course, title="Other")
        make_question(other, 1)
        release_quiz(other)
        self.client.force_login(self.student)
        self.assertContains(self.client.post(self.take(other), data), "form is invalid")
        self.assertFalse(QuizAttempt.objects.exists())

    def test_retry_returns_original_and_new_form_creates_new_attempt(self):
        data = self.payload()
        initial = self.client.post(self.take(), data)
        repeated = self.client.post(self.take(), {**data, **self.answers(2, 2)})
        self.assertEqual(initial.url, repeated.url)
        self.assertEqual(QuizAttempt.objects.get().correct_count, 1)
        self.client.post(self.take(), self.payload())
        self.assertEqual(QuizAttempt.objects.count(), 2)

    def test_answer_insert_failure_rolls_back_attempt(self):
        data = self.payload()
        with patch.object(QuizAnswer.objects, "bulk_create", side_effect=IntegrityError("write failed")):
            with self.assertRaises(IntegrityError):
                self.client.post(self.take(), data)
        self.assertFalse(QuizAttempt.objects.exists())
        self.assertFalse(QuizAnswer.objects.exists())
        self.assertEqual(self.client.post(self.take(), data).status_code, 302)

    def test_csrf_required_for_submission(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        data = self.payload()
        self.assertEqual(client.post(self.take(), data).status_code, 403)
        client.get(self.take())
        data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertEqual(client.post(self.take(), data).status_code, 302)


class ResultsTests(AssessmentCase):
    def setUp(self):
        release_quiz(self.quiz)
        self.client.force_login(self.student)
        self.client.post(self.take(), self.payload())
        self.attempt = QuizAttempt.objects.get()

    def test_independent_best_scores_and_lesson_progress(self):
        other = Quiz.objects.create(course=self.course, title="Second quiz")
        q = make_question(other, 1)
        release_quiz(other)
        self.assertContains(self.client.get(reverse("learning:dashboard")), "Not attempted")
        data = {"token": self.client.get(self.take(other)).context["token"], "action": "submit",
                f"q_{q.pk}": q.choices.get(is_correct=False).pk}
        self.client.post(self.take(other), data)
        response = self.client.get(reverse("learning:dashboard"))
        self.assertContains(response, "Best 1/2 (50%)")
        self.assertContains(response, "Best 0/1 (0%)")
        self.assertContains(response, "0 of 1 lessons completed")

    def test_history_result_and_gradebook_isolation(self):
        history = url("history", self.quiz.pk, self.entry.pk)
        result = url("result", self.attempt.pk)
        for user, status in [(self.peer, 404), (self.other, 404), (self.owner, 200)]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(result).status_code, status)
            self.assertEqual(self.client.get(history).status_code, status)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url("gradebook", self.quiz.pk)).status_code, 404)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(url("gradebook", self.quiz.pk)).status_code, 403)

    def test_gradebook_includes_unattempted_and_constant_queries(self):
        self.client.force_login(self.owner)
        path = url("gradebook", self.quiz.pk)
        with CaptureQueriesContext(connection) as first:
            self.client.get(path)
        Enrollment.objects.create(student=self.peer, course=self.course)
        with CaptureQueriesContext(connection) as second:
            response = self.client.get(path)
        self.assertEqual(len(first), len(second))
        self.assertContains(response, "Not attempted")
        self.assertContains(response, "1/2")
        self.assertContains(response, self.peer.username)

    def test_withdrawal_preserves_results_and_republication_reopens_quiz(self):
        data = self.payload()
        self.course.status = Status.DRAFT
        self.course.save()
        self.assertEqual(self.client.get(self.take()).status_code, 404)
        self.assertEqual(self.client.post(self.take(), data).status_code, 404)
        self.assertContains(self.client.get(reverse("learning:dashboard")), "Attempt history")
        self.assertContains(self.client.get(url("result", self.attempt.pk)), "Correct answer:")
        self.assertContains(self.client.get(url("history", self.quiz.pk, self.entry.pk)), "50%")
        self.course.status = Status.PUBLISHED
        self.course.save()
        self.assertEqual(self.client.get(self.take()).status_code, 200)
        self.assertEqual(QuizAttempt.objects.count(), 1)

    def test_attempt_answer_and_referenced_content_are_protected(self):
        answer = self.attempt.answers.first()
        for item in [self.attempt, answer, self.q1, self.q1.choices.first()]:
            with self.assertRaises(ProtectedError), transaction.atomic():
                item.delete()
            with self.assertRaises(ValidationError):
                item.save()
        self.assertEqual(self.attempt.answers.count(), 2)

    def test_bulk_writes_cannot_change_a_released_assessment_or_result(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.q1.choices.update(text="Changed key")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Question.objects.bulk_create([Question(quiz=self.quiz, prompt="Extra", position=3)])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Quiz.objects.filter(pk=self.quiz.pk).update(released_at=None)
        with self.assertRaises(IntegrityError), transaction.atomic():
            QuizAttempt.objects.filter(pk=self.attempt.pk).update(correct_count=0)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.attempt.answers.update(selected_choice=self.q1.choices.first())
        self.assertEqual(self.attempt.answers.count(), 2)

    def test_admin_cannot_change_released_quiz_or_add_children_and_results(self):
        staff = get_user_model().objects.create_superuser("admin-test", password=None)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(url("result", self.attempt.pk)).status_code, 200)
        for model, item in [("quiz", self.quiz), ("question", self.q1), ("choice", self.q1.choices.first()),
                            ("quizattempt", self.attempt), ("quizanswer", self.attempt.answers.first())]:
            self.assertEqual(self.client.post(reverse(f"admin:assessments_{model}_change", args=[item.pk])).status_code, 403)
            self.assertEqual(self.client.post(reverse(f"admin:assessments_{model}_delete", args=[item.pk])).status_code, 403)
        response = self.client.post(reverse("admin:assessments_question_add"),
                                    {"quiz": self.quiz.pk, "prompt": "Extra", "position": 3})
        self.assertContains(response, "Released quiz content is read-only")
        self.assertEqual(self.quiz.questions.count(), 2)
        self.assertEqual(self.client.post(reverse("admin:assessments_quizattempt_add")).status_code, 403)


class ConcurrentSubmissionTests(TransactionTestCase):
    def test_two_connections_submit_one_token(self):
        """Race independent clients on a private file, using SQLite's deployed locking mode."""
        teacher = get_user_model().objects.create_user("teacher", role=Role.INSTRUCTOR)
        student = get_user_model().objects.create_user("student")
        course = make_course(teacher, "Studio")
        Enrollment.objects.create(student=student, course=course)
        quiz = Quiz.objects.create(course=course, title="Assessment")
        q = make_question(quiz, 1)
        release_quiz(quiz)
        self.client.force_login(student)
        path = url("take", quiz.pk)
        data = {"token": self.client.get(path).context["token"], "action": "submit",
                f"q_{q.pk}": q.choices.first().pk}
        barrier = Barrier(2)
        with TemporaryDirectory(dir=settings.BASE_DIR) as directory:
            filename = str(Path(directory) / "concurrent.sqlite3")
            destination = sqlite3.connect(filename)
            try:
                connection.connection.backup(destination)
            finally:
                destination.close()

            def submit():
                connection.settings_dict = {**connection.settings_dict, "NAME": filename}
                client = Client()
                client.cookies = self.client.cookies.copy()
                try:
                    barrier.wait(timeout=10)
                    response = client.post(path, data)
                    return response.status_code, response.url
                finally:
                    connection.close()

            with ThreadPoolExecutor(max_workers=2) as workers:
                futures = [workers.submit(submit) for _ in range(2)]
                results = [future.result(timeout=20) for future in futures]
            self.assertEqual(results[0], results[1])
            self.assertEqual(results[0][0], 302)
            db = sqlite3.connect(filename)
            try:
                for table in ("assessments_quizattempt", "assessments_quizanswer"):
                    self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 1)
            finally:
                db.close()
