from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models


class Role(models.TextChoices):
    STUDENT = "student", "Student"
    INSTRUCTOR = "instructor", "Instructor"


class User(AbstractUser):
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)

    def validate_role_history(self):
        if self._state.adding:
            return
        if self.role != Role.INSTRUCTOR and self.taught_courses.exists():
            raise ValidationError({"role": "Reassign this instructor's courses before changing their role."})
        if self.role != Role.STUDENT and self.enrollments.exists():
            raise ValidationError({"role": "This account must retain its student role to preserve enrollment history."})

    def clean(self):
        super().clean()
        self.validate_role_history()

    def save(self, *args, **kwargs):
        fields = kwargs.get("update_fields")
        if fields is None or "role" in fields:
            self.validate_role_history()
        return super().save(*args, **kwargs)

    class Meta(AbstractUser.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=Role.values), name="accounts_valid_role"),
        ]
