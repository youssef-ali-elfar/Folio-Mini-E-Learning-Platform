from django.urls import path

from . import authoring, reports, views

app_name = "assessments"
urlpatterns = [
    path("courses/<int:course_id>/quizzes/", authoring.manage, name="manage"),
    path("courses/<int:course_id>/quizzes/new/", authoring.quiz_form, name="create"),
    path("quizzes/<int:pk>/builder/", authoring.builder, name="builder"),
    path("quizzes/<int:pk>/preview/", authoring.builder, {"preview": True}, name="preview"),
    path("quizzes/<int:pk>/edit/", authoring.quiz_form, name="edit"),
    path("quizzes/<int:pk>/delete/", authoring.remove, name="delete"),
    path("quizzes/<int:pk>/release/", authoring.release, name="release"),
    path("quizzes/<int:pk>/questions/new/", authoring.question_form, name="question_create"),
    path("quizzes/<int:pk>/questions/<int:question_id>/edit/", authoring.question_form, name="question_edit"),
    path("quizzes/<int:pk>/questions/<int:question_id>/delete/", authoring.remove, name="question_delete"),
    path("quizzes/<int:pk>/take/", views.take, name="take"),
    path("quizzes/<int:pk>/gradebook/", reports.gradebook, name="gradebook"),
    path("quizzes/<int:pk>/history/<int:enrollment_id>/", reports.history, name="history"),
    path("results/<int:pk>/", reports.result, name="result"),
]
