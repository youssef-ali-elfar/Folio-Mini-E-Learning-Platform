import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from assessments.models import Choice, Question, Quiz, QuizAnswer, QuizAttempt
from courses.models import Course, Lesson, Status
from learning.models import Enrollment, LessonProgress


class DemoSeedTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.local = TemporaryDirectory(dir=settings.BASE_DIR)
        cls.override = override_settings(BASE_DIR=Path(cls.local.name))
        cls.override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.override.disable()
        cls.local.cleanup()

    @classmethod
    def setUpTestData(cls):
        cls.original = User.objects.create_user("existing-student", password=None)
        cls.password_before = cls.original.password
        call_command("seed_demo", stdout=StringIO())

    def manifest(self):
        return json.loads(next((Path(self.local.name) / ".local").glob("demo-*.json")).read_text())

    def test_counts_valid_keys_and_idempotence(self):
        models = [User, Course, Lesson, Quiz, Question, Choice, Enrollment, LessonProgress, QuizAttempt, QuizAnswer]
        before = [list(model.objects.order_by("pk").values()) for model in models]
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(before, [list(model.objects.order_by("pk").values()) for model in models])
        self.assertEqual([User.objects.count(), Course.objects.count(), Lesson.objects.count(),
                          Quiz.objects.count(), Question.objects.count(), Choice.objects.count()],
                         [14, 6, 30, 12, 60, 240])
        self.assertEqual(Course.objects.filter(status=Status.PUBLISHED).count(), 6)
        for question in Question.objects.all():
            self.assertEqual(question.choices.filter(is_correct=True).count(), 1)
        self.assertTrue(QuizAttempt.objects.filter(correct_count=0).exists())
        self.assertTrue(QuizAttempt.objects.filter(correct_count=5).exists())
        self.original.refresh_from_db()
        self.assertEqual(self.original.password, self.password_before)

    def test_credentials_and_user_changes_are_preserved(self):
        account = self.manifest()["accounts"][0]
        user = User.objects.get(pk=account["id"])
        self.assertTrue(user.check_password(account["password"]))
        user.set_unusable_password()
        user.save()
        password = user.password
        course = user.taught_courses.first()
        course.status = Status.DRAFT
        course.save()
        call_command("seed_demo", stdout=StringIO())
        user.refresh_from_db()
        course.refresh_from_db()
        self.assertEqual(user.password, password)
        self.assertEqual(course.status, Status.DRAFT)

    def test_collision_leaves_existing_accounts_intact(self):
        with TemporaryDirectory(dir=settings.BASE_DIR) as clean, override_settings(BASE_DIR=Path(clean)):
            original = User.objects.get(username="demo_instructor_01")
            with self.assertRaises(CommandError):
                call_command("seed_demo", stdout=StringIO())
            self.assertTrue(User.objects.filter(pk=original.pk).exists())
            self.assertEqual(User.objects.count(), 14)

    def test_complete_seeded_student_instructor_workflow(self):
        student = User.objects.get(username="demo_student_01")
        self.client.force_login(student)
        course = Course.objects.get(title="Python Problem Solving")
        enroll = reverse("learning:enroll", args=[course.pk])
        self.client.post(enroll)
        self.client.post(enroll)
        entry = Enrollment.objects.get(student=student, course=course)
        lesson = course.lessons.first()
        complete = reverse("learning:complete", args=[course.pk, lesson.pk])
        self.client.post(complete)
        self.client.post(complete)
        self.assertEqual(entry.completions.filter(lesson=lesson).count(), 1)
        quiz = course.quizzes.first()
        take = reverse("assessments:take", args=[quiz.pk])
        for expected in [0, 5]:
            token = self.client.get(take).context["token"]
            data = {"token": token, "action": "submit", **{
                f"q_{q.pk}": q.choices.get(position=next(c.position for c in q.choices.all() if c.is_correct == bool(expected))).pk
                for q in quiz.questions.prefetch_related("choices")
            }}
            result = self.client.post(take, data, follow=True)
            attempt = result.context["attempt"]
            self.assertEqual(attempt.correct_count, expected)
            self.assertEqual(self.client.post(take, data).url, reverse("assessments:result", args=[attempt.pk]))
        self.assertEqual(self.client.get(reverse("courses:roster", args=[course.pk])).status_code, 403)
        self.client.force_login(course.instructor)
        self.assertContains(self.client.get(reverse("assessments:gradebook", args=[quiz.pk])), student.username)
        self.client.post(reverse("courses:withdraw", args=[course.pk]))
        self.client.force_login(student)
        self.assertEqual(self.client.get(take).status_code, 404)
        self.assertContains(self.client.get(reverse("assessments:result", args=[attempt.pk])), "100%")
        self.client.force_login(course.instructor)
        self.client.post(reverse("courses:publish", args=[course.pk]))
        self.client.force_login(student)
        self.assertEqual(self.client.get(take).status_code, 200)
