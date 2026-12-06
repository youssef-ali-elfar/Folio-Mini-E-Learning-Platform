from django import forms
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm, UserCreationForm

from .models import Role, User


class RegistrationForm(UserCreationForm):
    role = forms.ChoiceField(label="Account type", choices=Role.choices, widget=forms.RadioSelect)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "role")


class AdminCreationForm(AdminUserCreationForm):
    class Meta(AdminUserCreationForm.Meta):
        model = User
        fields = ("username", "role")


class AdminChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
