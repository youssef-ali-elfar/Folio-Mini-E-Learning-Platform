from django.urls import path

from learning.views import roster
from . import views
from .models import Status

app_name = "courses"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("gradebooks/", views.gradebooks, name="gradebooks"),
    path("courses/new/", views.course_form, name="create"),
    path("courses/<int:pk>/edit/", views.course_form, name="edit"),
    path("courses/<int:pk>/preview/", views.preview, name="preview"),
    path("courses/<int:pk>/publish/", views.change_status, {"status": Status.PUBLISHED}, name="publish"),
    path("courses/<int:pk>/withdraw/", views.change_status, {"status": Status.DRAFT}, name="withdraw"),
    path("courses/<int:pk>/delete/", views.delete, name="delete"),
    path("courses/<int:pk>/lessons/", views.lessons, name="lessons"),
    path("courses/<int:pk>/students/", roster, name="roster"),
    path("courses/<int:pk>/lessons/new/", views.lesson_form, name="lesson_create"),
    path("courses/<int:pk>/lessons/<int:lesson_pk>/edit/", views.lesson_form, name="lesson_edit"),
    path("courses/<int:pk>/lessons/<int:lesson_pk>/delete/", views.delete, name="lesson_delete"),
    path("courses/<int:pk>/lessons/order/", views.reorder, name="reorder"),
]
