from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator, URLValidator
from django.db import models

from accounts.models import Role


has_text = RegexValidator(r"\S", "Enter some text.")


class Category(models.TextChoices):
    TECHNOLOGY = "technology", "Technology"
    SCIENCE = "science", "Science"
    BUSINESS = "business", "Business"
    HUMANITIES = "humanities", "Humanities"
    DESIGN = "design", "Design"


class Status(models.TextChoices):
    DRAFT = "draft", "Draft"
    PUBLISHED = "published", "Published"


class Course(models.Model):
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="taught_courses",
        limit_choices_to={"role": Role.INSTRUCTOR},
    )
    title = models.CharField(max_length=160, validators=[has_text])
    summary = models.TextField(max_length=2000, validators=[has_text])
    category = models.CharField(max_length=20, choices=Category.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [
            models.CheckConstraint(condition=models.Q(status__in=Status.values), name="course_valid_status"),
            models.CheckConstraint(condition=models.Q(category__in=Category.values), name="course_valid_category"),
        ]
        indexes = [models.Index(fields=["status", "category"], name="course_catalog_idx")]

    def __str__(self):
        return self.title

    def validate_publication(self):
        if not self.pk or not self.lessons.exists():
            raise ValidationError("Add at least one lesson before publishing.")
        for lesson in self.lessons.all():
            try:
                lesson.clean_fields(exclude={"course", "position"})
            except ValidationError as error:
                raise ValidationError(f"Review lesson {lesson.position} before publishing: "
                                      + " ".join(error.messages)) from error

    def clean(self):
        super().clean()
        if self.status == Status.PUBLISHED:
            self.validate_publication()

    @property
    def can_delete(self):
        return (self.status == Status.DRAFT and not self.enrollments.exists()
                and not self.quizzes.filter(released_at__isnull=False).exists())


class Lesson(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField(max_length=160, validators=[has_text])
    body = models.TextField("Lesson text", validators=[has_text])
    video_url = models.URLField("External video URL", blank=True, max_length=500,
                                validators=[URLValidator(schemes=["http", "https"])])
    position = models.PositiveIntegerField()

    class Meta:
        ordering = ("position",)
        constraints = [
            models.CheckConstraint(condition=models.Q(position__gt=0), name="lesson_positive_position"),
            models.UniqueConstraint(fields=["course", "position"], name="lesson_course_position"),
        ]

    def __str__(self):
        return self.title

    @property
    def can_delete(self):
        if self.completions.exists():
            return False
        return self.course.status == Status.DRAFT or self.course.lessons.exclude(pk=self.pk).exists()
