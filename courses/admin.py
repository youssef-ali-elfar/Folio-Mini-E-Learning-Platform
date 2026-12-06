from django.contrib import admin

from .forms import AdminLessonForm
from .models import Course, Lesson


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "instructor", "category", "status", "updated_at")
    list_filter = ("status", "category")
    search_fields = ("title", "summary", "instructor__username")
    list_select_related = ("instructor",)
    readonly_fields = ("created_at", "updated_at")
    actions = None

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (obj is None or obj.can_delete)


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    form = AdminLessonForm
    list_display = ("title", "course", "position")
    list_filter = ("course__status", "course__category")
    search_fields = ("title", "course__title")
    list_select_related = ("course",)
    actions = None

    def get_readonly_fields(self, request, obj=None):
        return ("course",) if obj else ()

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (obj is None or obj.can_delete)
