from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import Role
from courses.models import Category, Course, Lesson, Status
from courses.services import reorder_lessons
from .models import Enrollment, LessonProgress, progress_percent


class LearningFixture(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.teacher = users.create_user("teacher", role=Role.INSTRUCTOR)
        cls.other_teacher = users.create_user("other-teacher", role=Role.INSTRUCTOR)
        cls.student = users.create_user("learner")
        cls.peer = users.create_user("classmate")
        cls.course = Course.objects.create(title="Visual design", summary="Design principles",
                                           instructor=cls.teacher, category=Category.DESIGN)
        cls.first = Lesson.objects.create(course=cls.course, position=1, title="Form",
                                          body="Private lesson text", video_url="https://example.org/form")
        cls.second = Lesson.objects.create(course=cls.course, position=2, title="Colour", body="Colour wheel")
        cls.course.status = Status.PUBLISHED
        cls.course.save()
        cls.draft = Course.objects.create(title="Draft workshop", summary="Work", category=Category.DESIGN,
                                          instructor=cls.other_teacher)
        cls.foreign = Lesson.objects.create(course=cls.draft, position=1, title="Sketch", body="Sketching")

    def url(self, name, *args):
        return reverse(f"learning:{name}", args=args)

    def join(self, user=None):
        return Enrollment.objects.create(course=self.course, student=user or self.student)

    def setUp(self):
        self.client.force_login(self.student)


class EnrollmentTests(LearningFixture):
    def test_course_detail_changes_action_after_enrollment(self):
        detail = reverse("catalog:detail", args=[self.course.pk])
        self.assertContains(self.client.get(detail), "Enroll now")
        response = self.client.post(self.url("enroll", self.course.pk), follow=True)
        self.assertContains(response, "You are now enrolled.")
        self.assertContains(response, self.first.body)
        page = self.client.get(detail)
        self.assertContains(page, "Continue learning")
        self.assertNotContains(page, "Enroll now")
        self.assertNotContains(page, self.first.body)

    def test_enroll_is_idempotent_and_scoped_to_session_user(self):
        url = self.url("enroll", self.course.pk)
        self.client.post(url, {"student": self.peer.pk})
        row = Enrollment.objects.get()
        self.assertEqual(row.student_id, self.student.pk)
        self.assertContains(self.client.post(url, follow=True), "already enrolled")
        self.assertEqual(Enrollment.objects.count(), 1)
        self.assertEqual(Enrollment.objects.get().enrolled_at, row.enrolled_at)

    def test_anonymous_login_returns_to_course_detail(self):
        self.client.logout()
        response = self.client.post(self.url("enroll", self.course.pk))
        detail = reverse("catalog:detail", args=[self.course.pk])
        self.assertRedirects(response, reverse("accounts:login") + "?next=" + detail)
        self.assertFalse(Enrollment.objects.exists())

    def test_instructor_cannot_enroll(self):
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.post(self.url("enroll", self.course.pk)).status_code, 403)
        self.assertFalse(Enrollment.objects.exists())

    def test_draft_rejected(self):
        response = self.client.post(self.url("enroll", self.draft.pk), follow=True)
        self.assertContains(response, "unavailable for enrollment")
        self.assertFalse(Enrollment.objects.exists())

    def test_database_prevents_duplicate_enrollments(self):
        self.join()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.join()

    def test_csrf_and_post_required_for_both_mutations(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        enroll = self.url("enroll", self.course.pk)
        complete = self.url("complete", self.course.pk, self.first.pk)
        for url in (enroll, complete):
            self.assertEqual(client.get(url).status_code, 405)
            self.assertEqual(client.post(url).status_code, 403)
        self.assertFalse(Enrollment.objects.exists())
        client.get(reverse("catalog:detail", args=[self.course.pk]))
        token = client.cookies["csrftoken"].value
        for url in (enroll, complete):
            self.assertEqual(client.post(url, {"csrfmiddlewaretoken": token}).status_code, 302)
        self.assertEqual(LessonProgress.objects.count(), 1)


class ReaderTests(LearningFixture):
    def setUp(self):
        super().setUp()
        self.entry = self.join()
        self.reader = self.url("lesson", self.course.pk, self.first.pk)
        self.mark = self.url("complete", self.course.pk, self.first.pk)

    def test_reader_shows_order_content_and_navigation(self):
        response = self.client.get(self.reader)
        self.assertContains(response, self.first.body)
        self.assertContains(response, self.first.video_url)
        self.assertContains(response, "Next lesson")
        self.assertNotContains(response, "Previous lesson")
        self.assertEqual([row.pk for row in response.context["lessons"]], [self.first.pk, self.second.pk])
        second = self.client.get(self.url("lesson", self.course.pk, self.second.pk))
        self.assertContains(second, "Previous lesson")
        self.assertNotContains(second, "Next lesson")

    def test_nonmember_cannot_read_or_complete_using_anothers_enrollment(self):
        self.client.force_login(self.peer)
        for response in (self.client.get(self.reader), self.client.get(self.url("resume", self.course.pk)),
                         self.client.post(self.mark, {"enrollment": self.entry.pk})):
            self.assertEqual(response.status_code, 404)
            self.assertNotContains(response, self.first.body, status_code=404)
        self.assertFalse(LessonProgress.objects.exists())

    def test_foreign_lesson_id_rejected_on_read_and_write(self):
        for course_id, lesson_id in [(self.course.pk, self.foreign.pk), (self.draft.pk, self.first.pk)]:
            self.assertEqual(self.client.get(self.url("lesson", course_id, lesson_id)).status_code, 404)
            self.assertEqual(self.client.post(self.url("complete", course_id, lesson_id)).status_code, 404)
        self.assertFalse(LessonProgress.objects.exists())

    def test_guest_and_instructor_cannot_use_reader(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.reader).status_code, 302)
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.get(self.reader).status_code, 403)
        self.assertEqual(self.client.post(self.mark).status_code, 403)
        self.assertContains(self.client.get(reverse("courses:preview", args=[self.course.pk])), self.first.body)

    def test_completion_is_idempotent_and_session_scoped(self):
        self.assertContains(self.client.post(self.mark, follow=True), "1 of 2 lessons completed")
        record = LessonProgress.objects.get()
        self.assertEqual((record.enrollment, record.lesson), (self.entry, self.first))
        self.assertContains(self.client.post(self.mark, follow=True), "already complete")
        self.assertEqual(LessonProgress.objects.get().completed_at, record.completed_at)
        with self.assertRaises(IntegrityError), transaction.atomic():
            LessonProgress.objects.create(enrollment=self.entry, lesson=self.first)

    def test_continue_then_review_and_new_lesson(self):
        resume = self.url("resume", self.course.pk)
        self.assertRedirects(self.client.get(resume), self.reader)
        self.client.post(self.mark)
        self.assertRedirects(self.client.get(resume), self.url("lesson", self.course.pk, self.second.pk))
        self.client.post(self.url("complete", self.course.pk, self.second.pk))
        self.assertContains(self.client.get(resume), "All lessons completed")
        dash = self.client.get(self.url("dashboard"))
        self.assertContains(dash, "100%")
        self.assertEqual(dash.context["finished"], 1)
        third = Lesson.objects.create(course=self.course, position=3, title="Pattern", body="Patterns")
        dash = self.client.get(self.url("dashboard"))
        self.assertContains(dash, "2 of 3 lessons completed")
        self.assertContains(dash, "66%")
        self.assertEqual(dash.context["finished"], 0)
        self.assertRedirects(self.client.get(resume), self.url("lesson", self.course.pk, third.pk))

    def test_reorder_changes_resume_order_and_preserves_completions(self):
        third = Lesson.objects.create(course=self.course, position=3, title="Pattern", body="Patterns")
        self.client.post(self.mark)
        reorder_lessons(self.course, [self.first.pk, self.second.pk, third.pk], [2, 3, 1])
        self.assertRedirects(self.client.get(self.url("resume", self.course.pk)),
                             self.url("lesson", self.course.pk, third.pk))
        response = self.client.get(self.reader)
        self.assertTrue(response.context["done"])
        self.assertEqual(response.context["percent"], 33)

    def test_withdrawal_retains_progress_and_republication_restores_reader(self):
        self.client.post(self.mark)
        self.client.force_login(self.teacher)
        self.client.post(reverse("courses:withdraw", args=[self.course.pk]))
        self.client.force_login(self.student)
        dash = self.client.get(self.url("dashboard"))
        self.assertContains(dash, "Unavailable")
        self.assertContains(dash, "1 of 2 lessons completed")
        self.assertNotContains(dash, self.url("resume", self.course.pk))
        self.assertEqual(self.client.get(self.reader).status_code, 404)
        self.assertEqual(self.client.post(self.mark).status_code, 404)
        self.client.force_login(self.teacher)
        self.client.post(reverse("courses:publish", args=[self.course.pk]))
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.reader), "Lesson completed")
        self.assertEqual(self.entry.completions.count(), 1)


class ReportingTests(LearningFixture):
    def test_dashboard_queries_stay_constant_across_courses(self):
        self.join()
        def page_queries(user, url):
            self.client.force_login(user)
            with CaptureQueriesContext(connection) as queries:
                response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            return len(queries)

        student_url = self.url("dashboard")
        teacher_url = reverse("courses:dashboard")
        student_baseline = page_queries(self.student, student_url)
        teacher_baseline = page_queries(self.teacher, teacher_url)
        for index in range(3):
            course = Course.objects.create(instructor=self.teacher, title=f"Studio {index}", summary="Design",
                                           category=Category.DESIGN, status=Status.DRAFT)
            lesson = Lesson.objects.create(course=course, position=1, title="Intro", body="Start")
            course.status = Status.PUBLISHED
            course.save()
            entry = Enrollment.objects.create(course=course, student=self.student)
            LessonProgress.objects.create(enrollment=entry, lesson=lesson)
            self.assertEqual(entry.percent, 100)
        self.assertEqual(page_queries(self.student, student_url), student_baseline)
        self.assertEqual(page_queries(self.teacher, teacher_url), teacher_baseline)

    def test_zero_partial_and_isolated_dashboard(self):
        self.assertContains(self.client.get(self.url("dashboard")), "No enrollments yet")
        self.join(self.peer)
        self.assertEqual(self.client.get(self.url("dashboard")).context["total"], 0)
        entry = self.join()
        response = self.client.get(self.url("dashboard"))
        self.assertContains(response, "0 of 2 lessons completed")
        self.assertEqual(response.context["in_progress"], 0)
        LessonProgress.objects.create(enrollment=entry, lesson=self.first)
        response = self.client.get(self.url("dashboard"))
        self.assertContains(response, "50%")
        self.assertEqual(response.context["in_progress"], 1)
        self.client.force_login(self.peer)
        self.assertContains(self.client.get(self.url("dashboard")), "0 of 2 lessons completed")

    def test_zero_lesson_history_and_percent_bounds(self):
        self.join()
        self.course.status = Status.DRAFT
        self.course.save()
        self.course.lessons.all().delete()
        dash = self.client.get(self.url("dashboard"))
        self.assertContains(dash, "0 of 0 lessons completed")
        self.assertEqual(dash.context["finished"], 0)
        self.assertEqual(progress_percent(3, 2), 100)

    def test_roster_includes_zero_progress_and_rejects_other_roles_and_owners(self):
        entry = self.join()
        self.join(self.peer)
        LessonProgress.objects.create(enrollment=entry, lesson=self.first)
        url = reverse("courses:roster", args=[self.course.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.other_teacher)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.teacher)
        response = self.client.get(url)
        self.assertContains(response, self.student.username)
        self.assertContains(response, self.peer.username)
        self.assertContains(response, "0 of 2 lessons completed")
        self.assertContains(response, "1 of 2 lessons completed")
        dash = self.client.get(reverse("courses:dashboard"))
        self.assertContains(dash, "2 students")
        self.assertContains(dash, "2 lessons")

    def test_roster_query_count_constant_and_paginated(self):
        self.join()
        self.client.force_login(self.teacher)
        url = reverse("courses:roster", args=[self.course.pk])
        with CaptureQueriesContext(connection) as small:
            self.client.get(url)
        for index in range(26):
            self.join(get_user_model().objects.create_user(f"reader-{index}"))
        with CaptureQueriesContext(connection) as large:
            response = self.client.get(url)
        self.assertEqual(len(small), len(large))
        self.assertEqual(len(response.context["page"]), 25)
        self.assertEqual(len(self.client.get(url, {"page": 2}).context["page"]), 2)


class HistoryTests(LearningFixture):
    def setUp(self):
        super().setUp()
        self.entry = self.join()
        self.record = LessonProgress.objects.create(enrollment=self.entry, lesson=self.first)
        self.admin = get_user_model().objects.create_superuser("local-admin", password=None)

    def test_history_protects_parent_records_and_history_rows(self):
        for item in [self.course, self.first, self.student, self.entry, self.record]:
            with self.subTest(model=type(item).__name__), self.assertRaises(ProtectedError), transaction.atomic():
                type(item).objects.filter(pk=item.pk).delete()
        self.assertEqual(Enrollment.objects.count(), 1)
        self.assertEqual(LessonProgress.objects.count(), 1)

    def test_instructor_cannot_delete_completed_lesson_or_withdrawn_enrolled_course(self):
        self.client.force_login(self.teacher)
        args = [self.course.pk]
        self.client.post(reverse("courses:withdraw", args=args))
        self.assertContains(self.client.post(reverse("courses:delete", args=args), follow=True), "must be kept")
        url = reverse("courses:lesson_delete", args=[self.course.pk, self.first.pk])
        self.assertContains(self.client.post(url, follow=True), "must be kept")
        self.assertEqual(self.entry.completions.count(), 1)

    def test_role_changes_rejected_for_students_and_course_owners(self):
        for user, role in [(self.student, Role.INSTRUCTOR), (self.teacher, Role.STUDENT)]:
            user.role = role
            with self.assertRaises(ValidationError):
                user.save(update_fields=["role"])
            user.refresh_from_db()
            self.assertNotEqual(user.role, role)
        self.client.force_login(self.admin)
        url = reverse("admin:accounts_user_change", args=[self.student.pk])
        response = self.client.post(url, {"username": self.student.username, "role": Role.INSTRUCTOR,
                                         "date_joined_0": "2026-01-01", "date_joined_1": "12:00:00"})
        self.assertContains(response, "must retain its student role")

    def test_admin_rejects_cross_course_and_duplicate_records(self):
        self.client.force_login(self.admin)
        url = reverse("admin:learning_lessonprogress_add")
        self.assertContains(self.client.post(url, {"enrollment": self.entry.pk, "lesson": self.foreign.pk}),
                            "Choose a lesson from the enrolled course.")
        self.assertEqual(self.client.post(url, {"enrollment": self.entry.pk, "lesson": self.first.pk}).status_code, 200)
        self.assertEqual(LessonProgress.objects.count(), 1)
        self.assertEqual(self.client.post(url, {"enrollment": self.entry.pk, "lesson": self.second.pk}).status_code, 302)
        self.assertEqual(LessonProgress.objects.count(), 2)

    def test_admin_enrollment_validation_and_history_permissions(self):
        self.client.force_login(self.admin)
        url = reverse("admin:learning_enrollment_add")
        for student, course in [(self.teacher, self.course), (self.peer, self.draft), (self.student, self.course)]:
            self.assertEqual(self.client.post(url, {"student": student.pk, "course": course.pk}).status_code, 200)
        self.assertEqual(Enrollment.objects.count(), 1)
        self.assertEqual(self.client.post(url, {"student": self.peer.pk, "course": self.course.pk}).status_code, 302)
        for name, item in [("enrollment", self.entry), ("lessonprogress", self.record)]:
            change = reverse(f"admin:learning_{name}_change", args=[item.pk])
            self.assertEqual(self.client.get(change).status_code, 200)
            self.assertEqual(self.client.post(change).status_code, 403)
            delete = reverse(f"admin:learning_{name}_delete", args=[item.pk])
            self.assertEqual(self.client.post(delete, {"post": "yes"}).status_code, 403)

    def test_admin_cannot_delete_withdrawn_enrolled_course_or_completed_lesson(self):
        self.course.status = Status.DRAFT
        self.course.save()
        self.client.force_login(self.admin)
        for name, item in [("course", self.course), ("lesson", self.first)]:
            url = reverse(f"admin:courses_{name}_delete", args=[item.pk])
            self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)
