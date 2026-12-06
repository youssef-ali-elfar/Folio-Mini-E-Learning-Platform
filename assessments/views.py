from django.core.exceptions import ValidationError
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from accounts.models import Role
from accounts.permissions import role_required
from courses.models import Status
from courses.views import atomic_on_post
from learning.models import Enrollment
from .forms import AnswerForm
from .models import Choice, Quiz
from .services import issue_token, read_token, record_answers


@role_required(Role.STUDENT)
@require_http_methods(["GET", "POST"])
@atomic_on_post
def take(request, pk):
    entry = get_object_or_404(Enrollment, student=request.user, course__status=Status.PUBLISHED,
                              course__quizzes__pk=pk, course__quizzes__released_at__isnull=False)
    quiz = get_object_or_404(Quiz.objects.select_related("course"), pk=pk, course_id=entry.course_id,
                             released_at__isnull=False)
    choices = Choice.objects.only("id", "text", "position", "question_id")
    questions = list(quiz.questions.prefetch_related(Prefetch("choices", queryset=choices)))
    posted = request.method == "POST"
    form = AnswerForm(questions, request.POST if posted else None)
    token = request.POST.get("token", "") if posted else issue_token(entry, quiz)
    if posted:
        try:
            if len(request.POST.getlist("token")) != 1 or len(request.POST.getlist("action")) != 1:
                raise ValidationError("Submit one quiz form at a time.")
            nonce = read_token(token, entry, quiz)
            original = entry.attempts.filter(submission_token=nonce, quiz=quiz).first()
            if original:
                return redirect("assessments:result", pk=original.pk)
            action = request.POST["action"]
            if action not in ("edit", "review", "submit"):
                raise ValidationError("Review your answers before submitting.")
            if form.is_valid() and action != "edit":
                answers = {q.pk: form.cleaned_data[f"q_{q.pk}"] for q in questions}
                if action == "submit":
                    attempt = record_answers(entry, quiz, nonce, answers)
                    return redirect("assessments:result", pk=attempt.pk)
                review = [(q, next(c for c in q.choices.all() if c.pk == answers[q.pk])) for q in questions]
                return render(request, "assessments/confirm.html", {"quiz": quiz, "review": review, "token": token})
        except ValidationError as error:
            form.add_error(None, " ".join(error.messages))
    answered = sum(bool(request.POST.get(f"q_{q.pk}")) for q in questions)
    return render(request, "assessments/take.html", {
        "quiz": quiz, "form": form, "token": token, "total": len(questions), "answered": answered,
    })
