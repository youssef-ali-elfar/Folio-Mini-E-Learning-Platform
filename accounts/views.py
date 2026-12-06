from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from .forms import RegistrationForm
from .models import Role


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")

    initial_role = request.GET.get("role", Role.STUDENT)
    form = RegistrationForm(request.POST if request.method == "POST" else None,
                            initial={"role": initial_role if initial_role in Role.values else Role.STUDENT})
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("accounts:dashboard")
    return render(request, "accounts/register.html", {"form": form})


@login_required
@require_safe
def dashboard(request):
    if request.user.role == Role.STUDENT:
        return redirect("learning:dashboard")
    if request.user.role == Role.INSTRUCTOR:
        return redirect("courses:dashboard")
    raise PermissionDenied
