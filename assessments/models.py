from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models.deletion import ProtectedError
from django.db.models.signals import pre_delete
from django.dispatch import receiver

from courses.models import Course, has_text
from learning.models import Enrollment


class DraftContent(models.Model):
    """All ordinary content saves validate their parent and its release state."""
    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.locked():
            raise ValidationError("Released quiz content is read-only.")
        if self.pk:
            original = type(self).objects.filter(pk=self.pk).values_list(self.parent_field, flat=True).first()
            if original is not None and original != getattr(self, self.parent_field):
                raise ValidationError("Existing assessment content cannot move to another parent.")

    @transaction.atomic
    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class Quiz(DraftContent):
    parent_field = "course_id"
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="quizzes")
    title = models.CharField(max_length=160, validators=[has_text])
    instructions = models.TextField(blank=True)
    released_at = models.DateTimeField(null=True, blank=True, editable=False)

    def __str__(self):
        return self.title

    def locked(self):
        return self.released_at is not None or Quiz.objects.filter(pk=self.pk, released_at__isnull=False).exists()


class Question(DraftContent):
    parent_field = "quiz_id"
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    prompt = models.TextField(validators=[has_text])
    position = models.PositiveIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["quiz", "position"], name="question_position_in_quiz"),
            models.CheckConstraint(condition=models.Q(position__gt=0), name="positive_question_position"),
        ]

    def __str__(self):
        return self.prompt[:80]

    def locked(self):
        return Quiz.objects.filter(pk=self.quiz_id, released_at__isnull=False).exists()


class Choice(DraftContent):
    parent_field = "question_id"
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="choices")
    text = models.CharField(max_length=500, validators=[has_text])
    position = models.PositiveIntegerField()
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["question", "position"], name="choice_position_in_question"),
            models.UniqueConstraint(fields=["question"], condition=models.Q(is_correct=True), name="one_question_key"),
            models.CheckConstraint(condition=models.Q(position__gt=0), name="positive_choice_position"),
        ]

    def __str__(self):
        return self.text

    def locked(self):
        return Question.objects.filter(pk=self.question_id, quiz__released_at__isnull=False).exists()


class SubmittedRecord(models.Model):
    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Submitted assessment history is read-only.")
        self.full_clean()
        return super().save(*args, **kwargs)


class QuizAttempt(SubmittedRecord):
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="attempts")
    quiz = models.ForeignKey(Quiz, on_delete=models.PROTECT, related_name="attempts")
    submission_token = models.UUIDField(unique=True, editable=False)
    correct_count = models.PositiveIntegerField()
    question_count = models.PositiveIntegerField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at", "-pk"]
        indexes = [models.Index(fields=["enrollment", "quiz"], name="attempt_enrollment_quiz")]
        constraints = [
            models.CheckConstraint(condition=models.Q(question_count__gt=0), name="nonempty_attempt"),
            models.CheckConstraint(condition=models.Q(correct_count__gte=0, correct_count__lte=models.F("question_count")),
                                   name="attempt_score_in_range"),
        ]

    @property
    def percent(self):
        return self.correct_count * 100 // self.question_count

    def clean(self):
        super().clean()
        if self.enrollment_id and self.quiz_id and not Quiz.objects.filter(
            pk=self.quiz_id, released_at__isnull=False, course__enrollments__pk=self.enrollment_id,
        ).exists():
            raise ValidationError("Select a released quiz in the enrolled course.")


class QuizAnswer(SubmittedRecord):
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.PROTECT, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.PROTECT, related_name="answers")
    selected_choice = models.ForeignKey(Choice, on_delete=models.PROTECT, related_name="answers")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["attempt", "question"], name="one_answer_per_attempt_question")]

    def clean(self):
        super().clean()
        if self.selected_choice_id and self.question_id and not Choice.objects.filter(
            pk=self.selected_choice_id, question_id=self.question_id, question__quiz__attempts__pk=self.attempt_id,
        ).exists():
            raise ValidationError("The selected choice, question and attempt must belong together.")


@receiver(pre_delete, sender=Quiz)
@receiver(pre_delete, sender=Question)
@receiver(pre_delete, sender=Choice)
def protect_released_content(sender, instance, **kwargs):
    if instance.locked():
        raise ProtectedError("Released assessments must be preserved.", [instance])


@receiver(pre_delete, sender=QuizAttempt)
@receiver(pre_delete, sender=QuizAnswer)
def protect_results(sender, instance, **kwargs):
    raise ProtectedError("Submitted results must be preserved.", [instance])
