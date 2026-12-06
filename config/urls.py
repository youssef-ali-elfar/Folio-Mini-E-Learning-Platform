from django.contrib import admin
from django.urls import include, path
from courses.views import home

urlpatterns = [
    path("", home, name="home"),
    path("accounts/", include("accounts.urls")),
    path("student/", include("learning.urls")),
    path("assessments/", include("assessments.urls")),
    path("instructor/", include("courses.urls")),
    path("courses/", include("courses.public_urls")),
    path("admin/", admin.site.urls),
]
