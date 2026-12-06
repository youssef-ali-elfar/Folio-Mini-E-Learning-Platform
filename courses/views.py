from functools import wraps

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.models import Role
from accounts.permissions import role_required

from .forms import CourseForm, LessonForm
from .models import Category, Course, Lesson, Status
from .services import append_lesson, reorder_lessons


instructor_required = role_required(Role.INSTRUCTOR)


def atomic_on_post(view):
    """Read current state and write changes together, leaving GETs read-only."""
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if request.method == "POST":
            with transaction.atomic():
                return view(request, *args, **kwargs)
        return view(request, *args, **kwargs)

    return wrapped


def owned_course(request, pk):
    return get_object_or_404(Course, pk=pk, instructor=request.user)


@require_safe
def home(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")
    courses = Course.objects.filter(status=Status.PUBLISHED).select_related("instructor").annotate(
        lesson_count=Count("lessons"),
    ).order_by("-created_at", "-pk")[:3]
    return render(request, "courses/home.html", {"courses": courses})


@require_safe
def catalog(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    courses = Course.objects.filter(status=Status.PUBLISHED).select_related("instructor")
    if query:
        courses = courses.filter(Q(title__icontains=query) | Q(summary__icontains=query))
    if category:
        courses = courses.filter(category=category)
    courses = courses.annotate(lesson_count=Count("lessons")).order_by("-created_at", "-pk")
    page = Paginator(courses, 9).get_page(request.GET.get("page"))
    return render(request, "courses/catalog.html", {
        "page": page, "categories": Category.choices, "q": query, "category": category,
    })


@require_safe
def detail(request, pk):
    course = get_object_or_404(Course.objects.select_related("instructor"), pk=pk, status=Status.PUBLISHED)
    enrolled = request.user.is_authenticated and course.enrollments.filter(student=request.user).exists()
    return render(request, "courses/detail.html", {
        "course": course, "titles": course.lessons.values_list("title", flat=True), "enrolled": enrolled,
    })


@instructor_required
@require_safe
def dashboard(request):
    courses = request.user.taught_courses.annotate(
        lesson_count=Count("lessons", distinct=True), student_count=Count("enrollments", distinct=True),
        quiz_count=Count("quizzes", distinct=True),
    ).order_by("-created_at", "-pk")
    courses = list(courses)
    published = sum(course.status == Status.PUBLISHED for course in courses)
    return render(request, "courses/dashboard.html", {
        "courses": courses, "published": published, "drafts": len(courses) - published,
        "enrollment_count": sum(course.student_count for course in courses),
    })


@instructor_required
@require_safe
def gradebooks(request):
    courses = request.user.taught_courses.order_by("title", "pk").prefetch_related("quizzes")
    page = Paginator(courses, 12).get_page(request.GET.get("page"))
    return render(request, "courses/gradebooks.html", {"page": page})


@instructor_required
@require_http_methods(["GET", "POST"])
@atomic_on_post
def course_form(request, pk=None):
    course = owned_course(request, pk) if pk is not None else Course(instructor=request.user)
    form = CourseForm(request.POST if request.method == "POST" else None, instance=course)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Course saved.")
        return redirect("courses:lessons", pk=course.pk)
    return render(request, "courses/form.html", {
        "form": form, "heading": "Edit course" if pk else "Create course", "course": course,
    })


@instructor_required
@require_safe
def preview(request, pk):
    return render(request, "courses/preview.html", {"course": owned_course(request, pk)})


@instructor_required
@require_POST
@transaction.atomic
def change_status(request, pk, status):
    course = owned_course(request, pk)
    course.status = status
    try:
        course.full_clean()
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        course.save(update_fields=["status", "updated_at"])
        messages.success(request, "Course published." if status == Status.PUBLISHED else "Course withdrawn.")
    return redirect("courses:lessons", pk=pk)


@instructor_required
@require_safe
def lessons(request, pk):
    course = owned_course(request, pk)
    completed = course.enrollments.filter(completions__lesson_id=OuterRef("pk"))
    lessons = course.lessons.annotate(has_completions=Exists(completed))
    return render(request, "courses/lessons.html", {"course": course, "lessons": lessons})


@instructor_required
@require_http_methods(["GET", "POST"])
@atomic_on_post
def lesson_form(request, pk, lesson_pk=None):
    course = owned_course(request, pk)
    lesson = get_object_or_404(course.lessons, pk=lesson_pk) if lesson_pk is not None else Lesson(course=course)
    form = LessonForm(request.POST if request.method == "POST" else None, instance=lesson)
    if request.method == "POST" and form.is_valid():
        if lesson_pk:
            form.save()
        else:
            append_lesson(course, form.save(commit=False))
        messages.success(request, "Lesson saved.")
        return redirect("courses:lessons", pk=pk)
    return render(request, "courses/form.html", {
        "form": form, "heading": "Edit lesson" if lesson_pk else "Add lesson", "course": course,
    })


@instructor_required
@require_POST
@transaction.atomic
def reorder(request, pk):
    course = owned_course(request, pk)
    try:
        reorder_lessons(course, request.POST.getlist("lesson_id"), request.POST.getlist("position"))
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        messages.success(request, "Lesson order saved.")
    return redirect("courses:lessons", pk=pk)


@instructor_required
@require_http_methods(["GET", "POST"])
@atomic_on_post
def delete(request, pk, lesson_pk=None):
    course = owned_course(request, pk)
    item = get_object_or_404(course.lessons, pk=lesson_pk) if lesson_pk is not None else course
    if not item.can_delete:
        reason = ("Withdraw the course before deleting its last lesson." if lesson_pk
                  else "Withdraw the course before deleting it.")
        if lesson_pk and item.completions.exists():
            reason = "This lesson has completion history and must be kept."
        elif not lesson_pk and course.enrollments.exists():
            reason = "This course has enrollment history and must be kept."
        elif not lesson_pk and course.quizzes.filter(released_at__isnull=False).exists():
            reason = "This course has released quizzes and must be kept."
        messages.error(request, reason)
        return redirect("courses:lessons", pk=pk)
    if request.method == "POST":
        item.delete()
        if lesson_pk:
            messages.success(request, "Lesson deleted.")
            return redirect("courses:lessons", pk=pk)
        messages.success(request, "Draft course deleted.")
        return redirect("courses:dashboard")
    return render(request, "courses/delete.html", {"course": course, "item": item, "is_lesson": bool(lesson_pk)})
