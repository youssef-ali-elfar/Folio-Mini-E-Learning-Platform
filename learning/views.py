from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_safe

from accounts.models import Role
from accounts.permissions import role_required
from assessments.reports import attach_quiz_summaries
from courses.models import Course, Status
from .models import Enrollment, LessonProgress, progress_percent
from .selectors import enrollment_reports


student_required = role_required(Role.STUDENT)


def published_enrollment(request, pk):
    return get_object_or_404(Enrollment.objects.select_related("course"), student=request.user,
                             course_id=pk, course__status=Status.PUBLISHED)


def syllabus(enrollment):
    completed = enrollment.completions.filter(lesson_id=OuterRef("pk"))
    return enrollment.course.lessons.only("id", "title", "position").annotate(done=Exists(completed))


@student_required
@require_safe
def dashboard(request):
    rows = list(enrollment_reports(request.user.enrollments.all()).order_by("-enrolled_at", "-pk"))
    attach_quiz_summaries(rows, request.user)
    return render(request, "learning/dashboard.html", {
        "has_quizzes": any(row.quiz_reports for row in rows),
        "enrollments": rows, "total": len(rows), "finished": sum(row.percent == 100 for row in rows),
        "in_progress": sum(0 < row.completed_count < row.total_count for row in rows),
    })


@require_POST
@transaction.atomic
def enroll(request, pk):
    if not request.user.is_authenticated:
        return redirect_to_login(reverse("catalog:detail", args=[pk]))
    if request.user.role != Role.STUDENT:
        raise PermissionDenied
    course = Course.objects.filter(pk=pk, status=Status.PUBLISHED).first()
    if course is None:
        messages.error(request, "This course is unavailable for enrollment.")
        return redirect("catalog:index")
    enrollment, created = Enrollment.objects.get_or_create(student=request.user, course=course)
    messages.success(request, "You are now enrolled." if created else "You are already enrolled.")
    return redirect("learning:resume", pk=enrollment.course_id)


@student_required
@require_safe
def resume(request, pk):
    enrollment = published_enrollment(request, pk)
    lessons = list(syllabus(enrollment))
    for item in lessons:
        if not item.done:
            return redirect("learning:lesson", pk=pk, lesson_pk=item.pk)
    return render(request, "learning/review.html", {"course": enrollment.course, "lessons": lessons})


@student_required
@require_safe
def lesson(request, pk, lesson_pk):
    enrollment = published_enrollment(request, pk)
    current = get_object_or_404(enrollment.course.lessons, pk=lesson_pk)
    lessons = list(syllabus(enrollment))
    index = next((i for i, item in enumerate(lessons) if item.pk == current.pk), None)
    if index is None:
        raise Http404
    completed = sum(item.done for item in lessons)
    return render(request, "learning/lesson.html", {
        "course": enrollment.course, "current": current, "lessons": lessons,
        "previous": lessons[index - 1] if index else None,
        "next_lesson": lessons[index + 1] if index + 1 < len(lessons) else None,
        "done": lessons[index].done, "completed": completed, "total": len(lessons),
        "percent": progress_percent(completed, len(lessons)),
    })


@student_required
@require_POST
@transaction.atomic
def complete(request, pk, lesson_pk):
    enrollment = published_enrollment(request, pk)
    current = get_object_or_404(enrollment.course.lessons, pk=lesson_pk)
    _, created = LessonProgress.objects.get_or_create(enrollment=enrollment, lesson=current)
    messages.success(request, "Lesson marked as completed." if created else "This lesson is already complete.")
    return redirect("learning:lesson", pk=pk, lesson_pk=lesson_pk)


@role_required(Role.INSTRUCTOR)
@require_safe
def roster(request, pk):
    course = get_object_or_404(Course, pk=pk, instructor=request.user)
    rows = enrollment_reports(course.enrollments.all()).order_by("student__username", "pk")
    page = Paginator(rows, 25).get_page(request.GET.get("page"))
    return render(request, "learning/roster.html", {"course": course, "page": page})
