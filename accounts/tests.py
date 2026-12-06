from django.contrib.auth import SESSION_KEY
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils.crypto import get_random_string

from .models import Role, User


class RegistrationTests(TestCase):
    def setUp(self):
        self.password = get_random_string(32)
        self.url = reverse("accounts:register")

    def registration_data(self, role=Role.STUDENT, **extra):
        return {
            "username": "new-member",
            "role": role,
            "password1": self.password,
            "password2": self.password,
            **extra,
        }

    def assert_signup(self, role, dashboard):
        response = self.client.post(self.url, self.registration_data(role), follow=True)
        user = User.objects.get(username="new-member")
        self.assertEqual(user.role, role)
        self.assertTrue(user.check_password(self.password))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(self.client.session[SESSION_KEY], str(user.pk))
        self.assertEqual(response.redirect_chain[-1][0], reverse(dashboard))
        self.assertContains(response, "Welcome, new-member")

    def test_student_registration(self):
        self.assert_signup(Role.STUDENT, "learning:dashboard")

    def test_instructor_registration(self):
        self.assert_signup(Role.INSTRUCTOR, "courses:dashboard")

    def test_duplicate_username(self):
        User.objects.create_user(username="new-member")
        response = self.client.post(self.url, self.registration_data())
        self.assertIn("username", response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_password_validators(self):
        for weak in ("a7", "password", "123456789012345"):
            with self.subTest(weak=weak):
                response = self.client.post(self.url, self.registration_data(password1=weak, password2=weak))
                self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(User.objects.exists())

    def test_password_confirmation(self):
        response = self.client.post(self.url, self.registration_data(password2="different"))
        self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(User.objects.exists())

    def test_administrative_role_rejected(self):
        response = self.client.post(self.url, self.registration_data("administrator"))
        self.assertIn("role", response.context["form"].errors)
        self.assertFalse(User.objects.exists())

    def test_registration_cannot_assign_administrative_privileges(self):
        data = self.registration_data(Role.INSTRUCTOR, is_staff="on", is_superuser="on",
                                      groups="1", user_permissions="1")
        self.client.post(self.url, data)
        user = User.objects.get()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.groups.exists())
        self.assertFalse(user.user_permissions.exists())
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)

    def test_role_database_constraint(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username="bad-role", role="administrator")

    def test_signup_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(self.url, self.registration_data()).status_code, 403)
        self.assertFalse(User.objects.exists())


class SessionAndDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = get_random_string(32)
        cls.student = User.objects.create_user("student-one", password=cls.password)
        cls.instructor = User.objects.create_user("instructor-one", role=Role.INSTRUCTOR, password=cls.password)

    def test_login_and_dashboard_redirect_for_each_role(self):
        for user, dashboard in [(self.student, "learning:dashboard"), (self.instructor, "courses:dashboard")]:
            with self.subTest(role=user.role):
                client = Client()
                response = client.post(reverse("accounts:login"), {
                    "username": user.username, "password": self.password,
                }, follow=True)
                self.assertEqual(response.redirect_chain, [
                    (reverse("accounts:dashboard"), 302), (reverse(dashboard), 302),
                ])
                self.assertContains(response, f"Welcome, {user.username}")

    def test_invalid_login(self):
        response = self.client.post(reverse("accounts:login"), {
            "username": self.student.username, "password": "incorrect",
        })
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_logout_requires_post_and_ends_session(self):
        self.client.force_login(self.student)
        url = reverse("accounts:logout")
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertIn(SESSION_KEY, self.client.session)
        self.assertRedirects(self.client.post(url), reverse("accounts:login"))
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertEqual(self.client.get(reverse("learning:dashboard")).status_code, 302)

    def test_logout_checks_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        dashboard = client.get(reverse("learning:dashboard"))
        self.assertContains(dashboard, "csrfmiddlewaretoken")
        self.assertEqual(client.post(reverse("accounts:logout")).status_code, 403)
        self.assertIn(SESSION_KEY, client.session)
        token = client.cookies["csrftoken"].value
        self.assertRedirects(client.post(reverse("accounts:logout"), {"csrfmiddlewaretoken": token}),
                             reverse("accounts:login"))
        self.assertNotIn(SESSION_KEY, client.session)

    def test_login_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse("accounts:login"), {
            "username": self.student.username, "password": self.password,
        })
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(SESSION_KEY, client.session)

    def test_guest_dashboards_redirect_to_login(self):
        for name in ("accounts:dashboard", "learning:dashboard", "courses:dashboard"):
            with self.subTest(name=name):
                url = reverse(name)
                self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")

    def test_each_role_denied_other_dashboard(self):
        for user, name in [(self.student, "courses:dashboard"), (self.instructor, "learning:dashboard")]:
            with self.subTest(role=user.role):
                self.client.force_login(user)
                self.assertEqual(self.client.get(reverse(name)).status_code, 403)

    def test_logged_in_registration_cannot_change_role(self):
        self.client.force_login(self.student)
        response = self.client.post(reverse("accounts:register"), {"role": Role.INSTRUCTOR})
        self.assertRedirects(response, reverse("accounts:dashboard"), fetch_redirect_response=False)
        self.student.refresh_from_db()
        self.assertEqual(self.student.role, Role.STUDENT)

    def test_staff_permissions_independent_of_learning_role(self):
        admin_user = User.objects.create_superuser("test-admin", password=None)
        self.client.force_login(admin_user)
        self.assertContains(self.client.get(reverse("admin:accounts_user_add")), 'name="role"')
        change_url = reverse("admin:accounts_user_change", args=[self.instructor.pk])
        self.assertContains(self.client.get(change_url), 'name="role"')
        self.assertEqual(self.client.get(reverse("courses:dashboard")).status_code, 403)
