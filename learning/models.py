from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.deletion import ProtectedError
from django.db.models.signals import pre_delete
from django.dispatch import receiver

from accounts.models import Role
from courses.models import Course, Lesson, Status


def progress_percent(completed, total):
    """Round down so only a fully completed syllabus displays 100%."""
    return min(100, completed * 100 // total) if total else 0


class Enrollment(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                related_name="enrollments", limit_choices_to={"role": Role.STUDENT})
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="enrollments")
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "course"], name="learning_student_course_once"),
        ]

    def __str__(self):
        return f"{self.student} / {self.course}"

    def clean(self):
        super().clean()
        if self._state.adding and self.course_id:
            if Course.objects.filter(pk=self.course_id, status=Status.DRAFT).exists():
                raise ValidationError({"course": "Only published courses accept enrollments."})

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Enrollment history is read-only.")
        self.full_clean(validate_constraints=False)
        return super().save(*args, **kwargs)

    @property
    def percent(self):
        """Report lists supply both counts in their query."""
        if hasattr(self, "completed_count"):
            return progress_percent(self.completed_count, self.total_count)
        return progress_percent(self.completions.count(), self.course.lessons.count())


class LessonProgress(models.Model):
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="completions")
    lesson = models.ForeignKey(Lesson, on_delete=models.PROTECT, related_name="completions")
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["enrollment", "lesson"], name="learning_enrollment_lesson_once"),
        ]
        verbose_name_plural = "lesson progress records"

    def __str__(self):
        return f"{self.enrollment} / {self.lesson}"

    def clean(self):
        super().clean()
        if not self.enrollment_id or not self.lesson_id:
            return
        course_id = Enrollment.objects.filter(pk=self.enrollment_id).values_list("course_id", flat=True).first()
        if course_id and not Lesson.objects.filter(pk=self.lesson_id, course_id=course_id).exists():
            raise ValidationError({"lesson": "Choose a lesson from the enrolled course."})
        if self._state.adding and Course.objects.filter(pk=course_id, status=Status.DRAFT).exists():
            raise ValidationError("Withdrawn courses do not accept completions.")

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Completion history is read-only.")
        self.full_clean(validate_constraints=False)
        return super().save(*args, **kwargs)


@receiver(pre_delete, sender=Enrollment)
@receiver(pre_delete, sender=LessonProgress)
def preserve_learning_history(sender, instance, **kwargs):
    raise ProtectedError("Learning history must be preserved.", [instance])
