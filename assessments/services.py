from uuid import UUID, uuid4

from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Max
from django.utils import timezone

from .models import Choice, Question, Quiz, QuizAnswer, QuizAttempt


@transaction.atomic
def release_quiz(quiz):
    quiz = Quiz.objects.get(pk=quiz.pk)
    if quiz.released_at:
        raise ValidationError("This quiz is already released.")
    questions = list(quiz.questions.prefetch_related("choices"))
    if not questions:
        raise ValidationError("Add at least one question before releasing the quiz.")
    for question in questions:
        choices = list(question.choices.all())
        if not question.prompt.strip() or len(choices) < 2 or any(not c.text.strip() for c in choices):
            raise ValidationError(f"Question {question.position} needs a prompt and at least two nonblank choices.")
        if sum(c.is_correct for c in choices) != 1:
            raise ValidationError(f"Select exactly one correct choice for question {question.position}.")
    # Positive, unique positions are guaranteed by the database, including after deletion.
    Quiz.objects.filter(pk=quiz.pk).update(released_at=timezone.now())


@transaction.atomic
def save_question(quiz, question, data):
    if quiz.locked():
        raise ValidationError("Released quiz content is read-only.")
    others = list(quiz.questions.exclude(pk=question.pk).values_list("pk", flat=True))
    if not 1 <= data["position"] <= len(others) + 1:
        raise ValidationError("Position must be within the current question list.")
    if not question.pk:
        question.position = (quiz.questions.aggregate(last=Max("position"))["last"] or 0) + 1
    question.prompt = data["prompt"]
    question.save()
    others.insert(data["position"] - 1, question.pk)
    questions = list(quiz.questions.all())
    quiz.questions.update(position=F("position") + max(q.position for q in questions))
    positions = {pk: i for i, pk in enumerate(others, start=1)}
    for item in questions:
        item.position = positions[item.pk]
    Question.objects.bulk_update(questions, ["position"])
    question.choices.all().delete()
    Choice.objects.bulk_create([
        Choice(question=question, position=i, text=text, is_correct=i == data["key"])
        for i, text in enumerate(data["options"], start=1)
    ])


TOKEN_SALT = "assessments.quiz-submission"


def issue_token(enrollment, quiz):
    return signing.dumps([enrollment.pk, quiz.pk, uuid4().hex], salt=TOKEN_SALT)


def read_token(token, enrollment, quiz):
    try:
        owner, assessment, nonce = signing.loads(token, salt=TOKEN_SALT)
        if (owner, assessment) != (enrollment.pk, quiz.pk):
            raise ValueError
        return UUID(nonce)
    except (signing.BadSignature, ValueError, TypeError) as error:
        raise ValidationError("This form is invalid. Reopen the quiz to start an attempt.") from error


@transaction.atomic
def record_answers(enrollment, quiz, nonce, answers):
    """Called after form validation inside the submission's write transaction."""
    previous = QuizAttempt.objects.filter(enrollment=enrollment, quiz=quiz, submission_token=nonce).first()
    if previous:
        return previous
    questions = set(quiz.questions.values_list("pk", flat=True))
    choices = list(Choice.objects.filter(pk__in=answers.values(), question__quiz=quiz))
    if set(answers) != questions or {c.question_id: c.pk for c in choices} != answers:
        raise ValidationError("Submit one eligible choice for every question.")
    attempt = QuizAttempt.objects.create(enrollment=enrollment, quiz=quiz, submission_token=nonce,
                                         correct_count=sum(c.is_correct for c in choices), question_count=len(questions))
    QuizAnswer.objects.bulk_create([
        QuizAnswer(attempt=attempt, question_id=q, selected_choice_id=c) for q, c in answers.items()
    ])
    return attempt
