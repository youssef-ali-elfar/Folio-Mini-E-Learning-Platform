from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.models import Role
from accounts.permissions import role_required
from courses.views import atomic_on_post, owned_course

from .forms import QuestionForm, QuizForm
from .models import Question, Quiz
from .services import release_quiz, save_question


instructor = role_required(Role.INSTRUCTOR)


def owned_quiz(request, pk, draft=False):
    quizzes = Quiz.objects.select_related("course").filter(course__instructor=request.user)
    if draft:
        quizzes = quizzes.filter(released_at__isnull=True)
    return get_object_or_404(quizzes, pk=pk)


@instructor
@require_safe
def manage(request, course_id):
    course = owned_course(request, course_id)
    return render(request, "assessments/manage.html", {"course": course, "quizzes": course.quizzes.order_by("pk")})


@instructor
@require_http_methods(["GET", "POST"])
@atomic_on_post
def quiz_form(request, course_id=None, pk=None):
    quiz = owned_quiz(request, pk, draft=True) if pk is not None else Quiz(course=owned_course(request, course_id))
    form = QuizForm(request.POST if request.method == "POST" else None, instance=quiz)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("assessments:builder", pk=quiz.pk)
    return render(request, "assessments/form.html", {
        "quiz": quiz, "form": form, "heading": "Edit quiz" if quiz.pk else "Create quiz",
    })


@instructor
@require_safe
def builder(request, pk, preview=False):
    quiz = owned_quiz(request, pk)
    return render(request, "assessments/builder.html", {
        "quiz": quiz, "questions": quiz.questions.prefetch_related("choices"), "preview": preview,
    })


@instructor
@require_http_methods(["GET", "POST"])
@atomic_on_post
def question_form(request, pk, question_id=None):
    quiz = owned_quiz(request, pk, draft=True)
    question = get_object_or_404(quiz.questions, pk=question_id) if question_id is not None else Question(quiz=quiz)
    ids = list(quiz.questions.values_list("pk", flat=True))
    choices = list(question.choices.all()) if question.pk else []
    initial = {
        "prompt": question.prompt, "position": ids.index(question.pk) + 1 if question.pk else len(ids) + 1,
        "options": "\n".join(c.text for c in choices),
        "key": next((i for i, c in enumerate(choices, 1) if c.is_correct), None),
    }
    form = QuestionForm(request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            save_question(quiz, question, form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, " ".join(error.messages))
        else:
            return redirect("assessments:builder", pk=pk)
    return render(request, "assessments/form.html", {
        "quiz": quiz, "form": form, "heading": "Edit question" if question.pk else "Add question",
    })


@instructor
@require_http_methods(["GET", "POST"])
@atomic_on_post
def remove(request, pk, question_id=None):
    quiz = owned_quiz(request, pk, draft=True)
    item = get_object_or_404(quiz.questions, pk=question_id) if question_id is not None else quiz
    if request.method == "POST":
        item.delete()
        if question_id is not None:
            return redirect("assessments:builder", pk=pk)
        return redirect("assessments:manage", course_id=quiz.course_id)
    return render(request, "assessments/delete.html", {"quiz": quiz, "item": item})


@instructor
@require_POST
@atomic_on_post
def release(request, pk):
    quiz = owned_quiz(request, pk)
    try:
        release_quiz(quiz)
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        messages.success(request, "Quiz released. Its questions and answer key are now fixed.")
    return redirect("assessments:builder", pk=pk)
