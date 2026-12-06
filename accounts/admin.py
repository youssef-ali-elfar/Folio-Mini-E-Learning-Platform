from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import AdminChangeForm, AdminCreationForm
from .models import User


@admin.register(User)
class LearningUserAdmin(UserAdmin):
    form = AdminChangeForm
    add_form = AdminCreationForm
    fieldsets = UserAdmin.fieldsets + (("Learning profile", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Learning profile", {"fields": ("role",)}),)
    list_display = UserAdmin.list_display + ("role",)
    list_filter = UserAdmin.list_filter + ("role",)
