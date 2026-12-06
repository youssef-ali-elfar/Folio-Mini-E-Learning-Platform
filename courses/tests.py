from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import Role
from .models import Category, Course, Lesson, Status
from .services import reorder_lessons


class CourseFixture(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("teacher", role=Role.INSTRUCTOR)
        cls.other = users.create_user("second-teacher", role=Role.INSTRUCTOR)
        cls.student = users.create_user("learner")
        cls.draft = Course.objects.create(instructor=cls.owner, title="Draft studio",
                                          category=Category.DESIGN, summary="Design practice.")
        cls.first = Lesson.objects.create(course=cls.draft, position=1, title="Composition",
                                          body="Private instructor text.", video_url="https://example.org/video")
        cls.second = Lesson.objects.create(course=cls.draft, position=2, title="Contrast", body="Examples.")

    def url(self, action, *extra):
        return reverse(f"courses:{action}", args=[self.draft.pk, *extra])

    def publish(self):
        return self.client.post(self.url("publish"), follow=True)


class AuthoringTests(CourseFixture):
    def setUp(self):
        self.client.force_login(self.owner)

    def test_create_draft_and_edit_owned_course(self):
        data = {"title": "Biology", "summary": "Explore cells.", "category": "science",
                "status": "published", "instructor": self.other.pk}
        response = self.client.post(reverse("courses:create"), data)
        course = Course.objects.get(title="Biology")
        self.assertRedirects(response, reverse("courses:lessons", args=[course.pk]))
        self.assertEqual((course.status, course.instructor), (Status.DRAFT, self.owner))
        data["title"] = "Cell biology"
        self.client.post(reverse("courses:edit", args=[course.pk]), data)
        course.refresh_from_db()
        self.assertEqual(course.title, "Cell biology")

    def test_course_form_requires_approved_category_title_and_summary(self):
        response = self.client.post(self.url("edit"), {"title": " ", "summary": "", "category": "invalid"})
        self.assertEqual(set(response.context["form"].errors), {"title", "summary", "category"})
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.title, "Draft studio")

    def test_other_instructor_cannot_read_or_mutate_owned_objects(self):
        self.client.force_login(self.other)
        for name, args in [
            ("edit", ()), ("delete", ()), ("publish", ()), ("withdraw", ()), ("lessons", ()),
            ("reorder", ()), ("lesson_create", ()), ("lesson_edit", (self.first.pk,)),
            ("lesson_delete", (self.first.pk,)), ("preview", ()),
        ]:
            with self.subTest(name=name):
                url = self.url(name, *args)
                response = self.client.get(url) if name in ("lessons", "preview") else self.client.post(url)
                self.assertEqual(response.status_code, 404)
        self.assertNotContains(self.client.get(reverse("courses:dashboard")), self.draft.title)
        self.assertEqual(self.draft.lessons.count(), 2)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, Status.DRAFT)

    def test_students_and_visitors_cannot_author(self):
        routes = [reverse("courses:create"), self.url("edit"), self.url("publish"),
                  self.url("lesson_create"), self.url("lesson_edit", self.first.pk), self.url("reorder")]
        self.client.force_login(self.student)
        for url in routes:
            self.assertEqual(self.client.post(url).status_code, 403)
        self.assertEqual(self.client.get(self.url("preview")).status_code, 403)
        self.assertIn(reverse("catalog:index"), self.client.get(reverse("learning:dashboard")).content.decode())
        self.client.logout()
        for url in routes:
            self.assertEqual(self.client.post(url).status_code, 302)

    def test_dashboard_and_preview_show_owned_course(self):
        response = self.client.get(reverse("courses:dashboard"))
        for text in (self.draft.title, "Draft", "Create course", "Manage lessons"):
            self.assertContains(response, text)
        preview = self.client.get(self.url("preview"))
        self.assertContains(preview, self.first.body)
        self.assertContains(preview, self.first.video_url)

    def test_publish_requires_a_valid_lesson(self):
        self.draft.lessons.all().delete()
        self.assertContains(self.publish(), "Add at least one lesson")
        Lesson.objects.create(course=self.draft, position=1, title="Invalid legacy content", body="   ")
        self.assertContains(self.publish(), "Review lesson")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, Status.DRAFT)

    def test_publish_then_withdraw_preserves_lessons_and_closes_catalog(self):
        self.publish()
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, Status.PUBLISHED)
        detail = reverse("catalog:detail", args=[self.draft.pk])
        self.assertEqual(self.client.get(detail).status_code, 200)
        self.client.post(self.url("withdraw"))
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(list(self.draft.lessons.all()), [self.first, self.second])
        self.assertNotContains(self.client.get(reverse("catalog:index")), self.draft.title)

    def test_delete_requires_confirmation_and_draft_state(self):
        self.publish()
        self.client.post(self.url("delete"))
        self.assertTrue(Course.objects.filter(pk=self.draft.pk).exists())
        self.client.post(self.url("withdraw"))
        self.assertContains(self.client.get(self.url("delete")), "Confirm deletion")
        self.assertTrue(Course.objects.filter(pk=self.draft.pk).exists())
        self.client.post(self.url("delete"))
        self.assertFalse(Course.objects.filter(pk=self.draft.pk).exists())
        self.assertFalse(Lesson.objects.filter(course_id=self.draft.pk).exists())

    def test_mutations_require_post_and_csrf(self):
        for action in ("publish", "withdraw", "reorder"):
            self.assertEqual(self.client.get(self.url(action)).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        for url in (self.url("publish"), self.url("delete"), self.url("reorder"), self.url("lesson_create")):
            self.assertEqual(client.post(url).status_code, 403)


class LessonTests(CourseFixture):
    def setUp(self):
        self.client.force_login(self.owner)
        self.foreign_course = Course.objects.create(instructor=self.other, title="Other",
                                                    summary="Elsewhere", category=Category.BUSINESS)
        self.foreign = Lesson.objects.create(course=self.foreign_course, title="Foreign", body="Private", position=1)

    def test_create_append_edit_and_optional_video(self):
        data = {"title": "Colour", "body": "Mix colours.", "video_url": "", "position": 1}
        self.client.post(self.url("lesson_create"), data)
        lesson = self.draft.lessons.get(title="Colour")
        self.assertEqual(lesson.position, 3)
        data.update(body="Revised text", video_url="http://example.org/lesson", course=self.foreign_course.pk)
        self.client.post(self.url("lesson_edit", lesson.pk), data)
        lesson.refresh_from_db()
        self.assertEqual((lesson.body, lesson.video_url, lesson.course, lesson.position),
                         ("Revised text", data["video_url"], self.draft, 3))

    def test_reject_invalid_lesson_text_and_non_web_video(self):
        response = self.client.post(self.url("lesson_edit", self.first.pk),
                                    {"title": "", "body": " ", "video_url": "ftp://example.org/movie"})
        self.assertEqual(set(response.context["form"].errors), {"title", "body", "video_url"})
        self.first.refresh_from_db()
        self.assertEqual(self.first.video_url, "https://example.org/video")

    def test_reorder_swaps_unique_positions_and_preserves_ids(self):
        response = self.client.post(self.url("reorder"), {
            "lesson_id": [self.first.pk, self.second.pk], "position": [2, 1],
        }, follow=True)
        self.assertContains(response, "Lesson order saved")
        self.assertEqual(list(self.draft.lessons.all()), [self.second, self.first])
        self.publish()
        detail = self.client.get(reverse("catalog:detail", args=[self.draft.pk]))
        self.assertEqual(list(detail.context["titles"]), ["Contrast", "Composition"])

    def test_reject_incomplete_foreign_duplicate_and_malformed_reorders(self):
        a, b = self.first.pk, self.second.pk
        cases = [([a], [1]), ([a, self.foreign.pk], [1, 2]), ([a, a], [1, 2]),
                 ([a, b], [1, 1]), ([a, b], [0, 2]), ([a, b], [2]), (["invalid", b], [1, 2])]
        for ids, positions in cases:
            with self.subTest(ids=ids, positions=positions):
                response = self.client.post(self.url("reorder"), {"lesson_id": ids, "position": positions}, follow=True)
                self.assertContains(response, 'class="feedback error"')
                self.assertEqual(list(self.draft.lessons.values_list("pk", "position")), [(a, 1), (b, 2)])
        self.foreign.refresh_from_db()
        self.assertEqual(self.foreign.position, 1)

    def test_nested_lesson_ids_must_exist_in_specified_course(self):
        for pk in (self.foreign.pk, 0):
            for action in ("lesson_edit", "lesson_delete"):
                self.assertEqual(self.client.post(self.url(action, pk)).status_code, 404)
        self.assertTrue(Lesson.objects.filter(pk=self.foreign.pk).exists())
        self.assertTrue(Course.objects.filter(pk=self.draft.pk).exists())

    def test_preserve_last_published_lesson(self):
        self.publish()
        self.client.post(self.url("lesson_delete", self.first.pk))
        response = self.client.post(self.url("lesson_delete", self.second.pk), follow=True)
        self.assertContains(response, "Withdraw the course before deleting its last lesson")
        self.assertEqual(list(self.draft.lessons.all()), [self.second])
        self.client.post(self.url("withdraw"))
        self.client.post(self.url("lesson_delete", self.second.pk))
        self.assertEqual(self.draft.lessons.count(), 0)

    def test_position_constraints(self):
        for invalid in (0, self.first.position):
            with self.subTest(position=invalid), self.assertRaises(IntegrityError), transaction.atomic():
                Lesson.objects.create(course=self.draft, title="Collision", body="Text", position=invalid)

    def test_reorder_rolls_back_temporary_positions_on_write_failure(self):
        with patch.object(QuerySet, "bulk_update", side_effect=IntegrityError("Failed write")):
            with self.assertRaises(IntegrityError):
                reorder_lessons(self.draft, [self.first.pk, self.second.pk], [2, 1])
        self.assertEqual(list(self.draft.lessons.values_list("pk", "position")),
                         [(self.first.pk, 1), (self.second.pk, 2)])


class CatalogTests(CourseFixture):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.draft.status = Status.PUBLISHED
        cls.draft.save()
        cls.hidden = Course.objects.create(instructor=cls.owner, title="Hidden course", summary="Design practice.",
                                           category=Category.DESIGN)
        cls.science = Course.objects.create(instructor=cls.other, title="Practice in science", summary="Experiments",
                                            category=Category.SCIENCE, status=Status.PUBLISHED)
        Lesson.objects.create(course=cls.science, title="Measurement", body="Details", position=1)

    def test_public_catalog_shows_published_only(self):
        response = self.client.get(reverse("catalog:index"))
        self.assertContains(response, self.draft.title)
        self.assertContains(response, self.science.title)
        self.assertNotContains(response, self.hidden.title)
        self.assertEqual(self.client.get(reverse("catalog:detail", args=[self.hidden.pk])).status_code, 404)

    def test_combined_category_and_search(self):
        url = reverse("catalog:index")
        response = self.client.get(url, {"q": "PRACTICE", "category": "design"})
        self.assertContains(response, self.draft.title)
        self.assertNotContains(response, self.science.title)
        self.assertNotContains(response, self.hidden.title)
        self.assertContains(self.client.get(url, {"q": "in science"}), self.science.title)
        self.assertContains(self.client.get(url, {"q": "unmatched"}), "No matching courses")

    def test_detail_and_catalog_do_not_disclose_lesson_material(self):
        for user in (None, self.student, self.other):
            if user:
                self.client.force_login(user)
            for url in (reverse("catalog:index"), reverse("catalog:detail", args=[self.draft.pk])):
                response = self.client.get(url)
                self.assertNotContains(response, self.first.body)
                self.assertNotContains(response, self.first.video_url)
            self.assertContains(response, self.first.title)

    def test_pagination_retains_search_and_category(self):
        for i in range(10):
            course = Course.objects.create(instructor=self.owner, title=f"Practice {i}", summary="Studio exercises",
                                           category=Category.DESIGN, status=Status.PUBLISHED)
            Lesson.objects.create(course=course, title="Start", body="Work", position=1)
        url = reverse("catalog:index")
        params = {"category": "design", "q": "Practice"}
        first = self.client.get(url, params)
        self.assertEqual(len(first.context["page"]), 9)
        self.assertTrue(first.context["page"].paginator.object_list.ordered)
        self.assertContains(first, "category=design&amp;q=Practice&amp;page=2")
        second = self.client.get(url, {**params, "page": 2})
        self.assertEqual(len(second.context["page"]), 2)
        self.assertFalse(set(first.context["page"]) & set(second.context["page"]))


class AdminTests(CourseFixture):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser("test-admin", password=None)
        self.client.force_login(self.admin)

    def test_admin_uses_course_publication_validation(self):
        self.draft.lessons.all().delete()
        url = reverse("admin:courses_course_change", args=[self.draft.pk])
        data = {"instructor": self.owner.pk, "title": "Updated", "summary": "Text", "category": "design",
                "status": "published", "_save": "Save"}
        self.assertContains(self.client.post(url, data), "Add at least one lesson")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, Status.DRAFT)
        Lesson.objects.create(course=self.draft, title="Ready", body="Text", position=1)
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, Status.PUBLISHED)

    def test_admin_preserves_published_course_and_last_lesson(self):
        self.draft.status = Status.PUBLISHED
        self.draft.save()
        self.second.delete()
        for model, item in (("course", self.draft), ("lesson", self.first)):
            url = reverse(f"admin:courses_{model}_delete", args=[item.pk])
            self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)
            listing = self.client.get(reverse(f"admin:courses_{model}_changelist"))
            self.assertNotContains(listing, 'value="delete_selected"')

    def test_admin_prevents_moving_or_invalidating_lessons(self):
        url = reverse("admin:courses_lesson_change", args=[self.first.pk])
        response = self.client.post(url, {"title": "Updated", "position": 2, "body": "Content",
                                          "video_url": "ftp://example.org/private", "_save": "Save"})
        self.assertContains(response, "Enter a valid URL")
        self.assertNotContains(response, 'name="course"')
        self.first.refresh_from_db()
        self.assertEqual(self.first.title, "Composition")

    def test_admin_shows_duplicate_position_error_on_edit(self):
        response = self.client.post(reverse("admin:courses_lesson_change", args=[self.first.pk]), {
            "title": self.first.title, "position": self.second.position, "body": "Updated", "_save": "Save",
        })
        self.assertContains(response, "Another lesson already uses this position")
        self.first.refresh_from_db()
        self.assertEqual(self.first.position, 1)
