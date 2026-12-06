import json
import hashlib
import os
import secrets
from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from assessments.models import Question, Quiz, QuizAttempt
from assessments.services import record_answers, release_quiz, save_question
from courses.demo_data import CURRICULA
from courses.models import Course, Lesson, Status
from courses.services import append_lesson
from learning.models import Enrollment, LessonProgress


def write_manifest(path, manifest):
    """Persist credentials before committing the associated database writes."""
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as output:
        json.dump(manifest, output, indent=2)
        output.flush()
        os.fsync(output.fileno())
    temporary.replace(path)


class Command(BaseCommand):
    help = "Create or resume the local Folio demonstration dataset without replacing existing records."

    def handle(self, *args, **options):
        # Each database has its own manifest, including isolated test databases.
        database = str(settings.DATABASES["default"]["NAME"])
        identity = hashlib.sha256(database.encode()).hexdigest()[:12]
        path = Path(settings.BASE_DIR) / ".local" / f"demo-{identity}.json"
        path.parent.mkdir(exist_ok=True)
        with transaction.atomic():
            if path.exists():
                manifest = json.loads(path.read_text(encoding="utf-8"))
            else:
                manifest = {"version": 1, "namespace": uuid4().hex, "accounts": [], "courses": []}
                names = ["Nadia Hassan", "Omar Saleh", "Leila Farouk",
                         "Adam Mansour", "Sara Ali", "Youssef Nabil", "Mariam Adel", "Hana Mostafa",
                         "Kareem Sami", "Salma Tarek", "Amr Khaled", "Nour Ibrahim", "Dina Samir"]
                for index, name in enumerate(names):
                    role = "instructor" if index < 3 else "student"
                    number = index + 1 if index < 3 else index - 2
                    username = f"demo_{role}_{number:02d}"
                    if get_user_model().objects.filter(username=username).exists():
                        raise CommandError(f"Username {username} is already in use. Existing accounts were preserved.")
                    manifest["accounts"].append({
                        "username": username, "role": role, "name": name, "password": secrets.token_urlsafe(24),
                    })
                write_manifest(path, manifest)

            users = []
            for account in manifest["accounts"]:
                user = get_user_model().objects.filter(username=account["username"]).first()
                if user:
                    known = account.get("id") == user.pk or (not account.get("id") and user.check_password(account["password"]))
                    if not known or user.role != account["role"] or user.is_staff or user.is_superuser:
                        raise CommandError("A demo account conflicts with an existing account. No records were overwritten.")
                else:
                    first, last = account["name"].split(" ", 1)
                    user = get_user_model().objects.create_user(
                        username=account["username"], password=account["password"], role=account["role"],
                        first_name=first, last_name=last,
                    )
                    account["id"] = user.pk
                users.append(user)
            instructors, students = users[:3], users[3:]
            courses = []
            for index, (title, category, units) in enumerate(CURRICULA):
                course, created = Course.objects.get_or_create(
                    instructor=instructors[index // 2], title=title,
                    defaults={"summary": f"Build practical skills in {title.lower()} through five short lessons, exercises and two quizzes.",
                              "category": category},
                )
                if created:
                    for topic, explanation, exercise, *_ in units:
                        lesson = Lesson(title=topic, body=f"{explanation}\n\nPractice\n{exercise}\n\nReflection\nExplain your reasoning to a classmate and compare your examples.")
                        lesson.full_clean(exclude=["course", "position"])
                        append_lesson(course, lesson)
                    for quiz_number in range(2):
                        quiz = Quiz.objects.create(course=course, title=f"{title} — {'Core concepts' if quiz_number == 0 else 'Applied practice'}",
                                                   instructions="Choose one answer per question. Review your selections before confirming submission.")
                        for position, unit in enumerate(units, 1):
                            prompt, choices = unit[3:5] if quiz_number == 0 else unit[5:7]
                            shift = (position + quiz_number) % len(choices)
                            ordered = choices[shift:] + choices[:shift]
                            save_question(quiz, Question(quiz=quiz), {
                                "prompt": prompt, "position": position, "options": ordered,
                                "key": ordered.index(choices[0]) + 1,
                            })
                        release_quiz(quiz)
                    course.status = Status.PUBLISHED
                    course.full_clean()
                    course.save()
                courses.append(course)

            # Only new enrollments receive initial activity. A repeat keeps manual demo changes intact.
            for course_index, course in enumerate(courses):
                if course.status != Status.PUBLISHED:
                    continue
                lessons = list(course.lessons.all())
                for student_index, student in enumerate(students):
                    if (student_index + course_index) % 3 == 0:
                        continue
                    enrollment, created = Enrollment.objects.get_or_create(student=student, course=course)
                    if not created:
                        continue
                    completed = (student_index + course_index * 2) % 6
                    for lesson in lessons[:completed]:
                        LessonProgress.objects.create(enrollment=enrollment, lesson=lesson)
                    for quiz_index, quiz in enumerate(course.quizzes.filter(released_at__isnull=False).order_by("pk")):
                        for attempt_index in range((student_index + course_index + quiz_index) % 3):
                            correct = (student_index + course_index * 2 + quiz_index + attempt_index * 2) % 6
                            answers = {}
                            for i, question in enumerate(quiz.questions.prefetch_related("choices")):
                                answers[question.pk] = next(c.pk for c in question.choices.all() if c.is_correct == (i < correct))
                            nonce = uuid5(NAMESPACE_URL, f"{manifest['namespace']}/{enrollment.pk}/{quiz.pk}/{attempt_index}")
                            record_answers(enrollment, quiz, nonce, answers)
            manifest["courses"] = [course.pk for course in courses]
            write_manifest(path, manifest)
        self.stdout.write(self.style.SUCCESS("Demo data ready. Existing accounts and activity preserved."))
        self.stdout.write(f"Private account credentials: {path}")
        self.stdout.write(f"Demo instructors: 3; students: 10; courses: {len(courses)}")
