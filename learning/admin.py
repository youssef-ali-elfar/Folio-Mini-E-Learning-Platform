from django.contrib import admin

from .models import Enrollment, LessonProgress


class HistoryAdmin(admin.ModelAdmin):
    """Authorized staff can add validated entries and inspect existing history."""
    actions = None

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Enrollment)
class EnrollmentAdmin(HistoryAdmin):
    list_display = ("student", "course", "enrolled_at")
    search_fields = ("student__username", "course__title")
    list_filter = ("course__status", "enrolled_at")
    list_select_related = ("student", "course")


@admin.register(LessonProgress)
class LessonProgressAdmin(HistoryAdmin):
    list_display = ("lesson", "enrollment", "completed_at")
    list_filter = ("completed_at", "lesson__course__category")
    search_fields = ("enrollment__student__username", "lesson__title", "lesson__course__title")
    list_select_related = ("lesson", "enrollment__student", "enrollment__course")
    autocomplete_fields = ("enrollment", "lesson")
