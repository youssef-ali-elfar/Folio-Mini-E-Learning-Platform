from django.urls import path

from . import views

app_name = "learning"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("courses/<int:pk>/enroll/", views.enroll, name="enroll"),
    path("courses/<int:pk>/learn/", views.resume, name="resume"),
    path("courses/<int:pk>/lessons/<int:lesson_pk>/", views.lesson, name="lesson"),
    path("courses/<int:pk>/lessons/<int:lesson_pk>/complete/", views.complete, name="complete"),
]
