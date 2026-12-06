from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Choice, Question, Quiz, QuizAnswer, QuizAttempt
from .services import release_quiz


class ContentAdmin(admin.ModelAdmin):
    actions = None

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or not obj.locked())

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (obj is None or not obj.locked())


@admin.register(Quiz)
class QuizAdmin(ContentAdmin):
    list_display = ("title", "course", "released_at")
    search_fields = ("title", "course__title")
    list_filter = ("released_at",)
    list_select_related = ("course",)
    actions = ["release_selected"]

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    @admin.action(permissions=["change"], description="Release selected draft quizzes")
    def release_selected(self, request, queryset):
        try:
            with transaction.atomic():
                for quiz in queryset:
                    release_quiz(quiz)
        except ValidationError as error:
            self.message_user(request, " ".join(error.messages), messages.ERROR)
        else:
            self.message_user(request, "Selected quizzes released.")


@admin.register(Question)
class QuestionAdmin(ContentAdmin):
    list_display = ("prompt", "quiz", "position")
    search_fields = ("prompt", "quiz__title")
    list_filter = ("quiz__released_at",)
    list_select_related = ("quiz",)


@admin.register(Choice)
class ChoiceAdmin(ContentAdmin):
    list_display = ("text", "question", "position", "is_correct")
    search_fields = ("text", "question__prompt")
    list_filter = ("is_correct", "question__quiz__released_at")
    list_select_related = ("question",)


class ResultAdmin(admin.ModelAdmin):
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(QuizAttempt)
class AttemptAdmin(ResultAdmin):
    list_display = ("quiz", "enrollment", "correct_count", "question_count", "submitted_at")
    search_fields = ("quiz__title", "enrollment__student__username")
    list_filter = ("submitted_at",)
    list_select_related = ("quiz", "enrollment__student", "enrollment__course")


@admin.register(QuizAnswer)
class AnswerAdmin(ResultAdmin):
    list_display = ("attempt_id", "question", "selected_choice")
    search_fields = ("question__prompt", "attempt__enrollment__student__username")
    list_filter = ("attempt__quiz",)
    list_select_related = ("question", "selected_choice")
