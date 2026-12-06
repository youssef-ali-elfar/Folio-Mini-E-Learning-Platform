from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from assessments.models import Quiz
from .models import Category, Course, Lesson, Status


class NavigationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.teacher = User.objects.create_user("teacher", role=Role.INSTRUCTOR)
        cls.student = User.objects.create_user("student")
        cls.course = Course.objects.create(title="Drawing techniques", summary="Learn form", instructor=cls.teacher,
                                           category=Category.DESIGN, status=Status.PUBLISHED)
        Lesson.objects.create(course=cls.course, title="Line", body="Private learning material", position=1)
        cls.draft = Course.objects.create(title="Hidden draft", summary="Draft", instructor=cls.teacher,
                                          category=Category.DESIGN)
        cls.quiz = Quiz.objects.create(course=cls.course, title="Line and shape")

    def test_public_landing_uses_only_published_previews(self):
        page = self.client.get(reverse("home"))
        self.assertTemplateUsed(page, "courses/home.html")
        self.assertContains(page, self.course.title)
        self.assertNotContains(page, self.draft.title)
        self.assertNotContains(page, "Private learning material")
        self.assertContains(page, reverse("catalog:detail", args=[self.course.pk]))
        self.assertContains(page, 'id="how"')

    def test_empty_library_and_signed_in_home(self):
        Course.objects.update(status=Status.DRAFT)
        self.assertContains(self.client.get("/"), "first published course")
        self.client.force_login(self.student)
        page = self.client.get("/", follow=True)
        self.assertEqual(page.redirect_chain[-1][0], reverse("learning:dashboard"))
        self.assertContains(page, 'id="my-quizzes"')
        self.assertNotContains(page, reverse("courses:gradebooks"))

    def test_registration_role_links_preserve_bound_selection(self):
        path = reverse("accounts:register")
        for role in Role.values:
            page = self.client.get(path, {"role": role})
            self.assertEqual(page.context["form"]["role"].value(), role)
            self.assertContains(page, 'type="radio"', count=2)
        self.assertEqual(self.client.get(path, {"role": "admin"}).context["form"]["role"].value(), Role.STUDENT)
        page = self.client.post(path + "?role=instructor", {"role": "student"})
        self.assertEqual(page.context["form"]["role"].value(), Role.STUDENT)
        self.assertTrue(page.context["form"].errors)

    def test_instructor_metrics_and_owned_gradebook_navigation(self):
        self.client.force_login(self.teacher)
        page = self.client.get(reverse("courses:dashboard"))
        self.assertEqual((page.context["published"], page.context["drafts"], page.context["enrollment_count"]), (1, 1, 0))
        self.assertContains(page, reverse("courses:gradebooks"))
        link = reverse("assessments:gradebook", args=[self.quiz.pk])
        self.assertContains(self.client.get(reverse("courses:gradebooks")), link)
        other = User.objects.create_user("other", role=Role.INSTRUCTOR)
        self.client.force_login(other)
        self.assertNotContains(self.client.get(reverse("courses:gradebooks")), link)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("courses:gradebooks")).status_code, 403)
