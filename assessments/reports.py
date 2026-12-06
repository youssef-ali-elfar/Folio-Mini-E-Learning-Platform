from collections import defaultdict

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Max, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from accounts.models import Role
from accounts.permissions import role_required
from courses.models import Status
from learning.models import Enrollment
from .authoring import owned_quiz
from .models import Choice, Quiz, QuizAttempt


def attach_quiz_summaries(enrollments, student):
    own = Q(attempts__enrollment__student=student)
    quizzes = Quiz.objects.filter(course__enrollments__student=student, released_at__isnull=False).annotate(
        times=Count("attempts", filter=own), best=Max("attempts__correct_count", filter=own),
        denominator=Max("attempts__question_count", filter=own),
    ).filter(Q(course__status=Status.PUBLISHED) | Q(times__gt=0)).order_by("pk")
    by_course = defaultdict(list)
    for quiz in quizzes:
        quiz.best_percent = quiz.best * 100 // quiz.denominator if quiz.times else None
        by_course[quiz.course_id].append(quiz)
    for entry in enrollments:
        entry.quiz_reports = by_course[entry.course_id]


def authorized_entries(user):
    entries = Enrollment.objects.select_related("course", "student")
    if user.is_staff and user.has_perms(["assessments.view_quizattempt", "assessments.view_quizanswer"]):
        return entries
    if user.role == Role.INSTRUCTOR:
        return entries.filter(course__instructor=user)
    return entries.filter(student=user)


@role_required(Role.INSTRUCTOR)
@require_safe
def gradebook(request, pk):
    quiz = owned_quiz(request, pk)
    for_quiz = Q(attempts__quiz=quiz)
    entries = quiz.course.enrollments.select_related("student").annotate(
        times=Count("attempts", filter=for_quiz), best=Max("attempts__correct_count", filter=for_quiz),
    ).order_by("student__username", "pk")
    return render(request, "assessments/gradebook.html", {
        "quiz": quiz, "page": Paginator(entries, 25).get_page(request.GET.get("page")),
        "denominator": quiz.questions.count(),
    })


@login_required
@require_safe
def history(request, enrollment_id, pk):
    entry = get_object_or_404(authorized_entries(request.user), pk=enrollment_id)
    quiz = get_object_or_404(entry.course.quizzes, pk=pk, released_at__isnull=False)
    attempts = entry.attempts.filter(quiz=quiz)
    if request.user == entry.student and entry.course.status != Status.PUBLISHED and not attempts.exists():
        raise Http404
    return render(request, "assessments/history.html", {
        "quiz": quiz, "entry": entry, "page": Paginator(attempts, 20).get_page(request.GET.get("page")),
    })


@login_required
@require_safe
def result(request, pk):
    attempts = QuizAttempt.objects.select_related("quiz__course", "enrollment__student")
    attempt = get_object_or_404(attempts, pk=pk, enrollment__in=authorized_entries(request.user))
    siblings = QuizAttempt.objects.filter(enrollment=attempt.enrollment, quiz=attempt.quiz)
    answers = list(attempt.answers.select_related("question", "selected_choice").order_by("question__position"))
    keys = dict(Choice.objects.filter(question__quiz=attempt.quiz, is_correct=True).values_list("question_id", "text"))
    for answer in answers:
        answer.correct_text = keys[answer.question_id]
    return render(request, "assessments/result.html", {
        "attempt": attempt, "answers": answers, "best": siblings.aggregate(value=Max("correct_count"))["value"],
        "previous": siblings.filter(pk__lt=attempt.pk)[:5],
    })
