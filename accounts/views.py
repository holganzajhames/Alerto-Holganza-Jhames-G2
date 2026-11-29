from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe

from .forms import ProfileForm, RegistrationForm, save_account_form
from .models import User


class AccountLoginView(LoginView):
    redirect_authenticated_user = True

    def get_success_url(self):
        return reverse("dashboard")


class AccountLogoutView(LogoutView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.success(request, "You have been signed out.")
        return response


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid() and save_account_form(form):
        messages.success(request, "Account created. You can now sign in.")
        return redirect("login")
    if request.method == "POST":
        messages.error(request, "Account could not be created. Correct the errors below.")
    return render(request, "accounts/register.html", {"form": form})


@login_required
@require_safe
def dashboard(request):
    return redirect("admin_dashboard" if request.user.is_staff else "student_dashboard")


@login_required
@require_safe
def student_dashboard(request):
    if request.user.is_staff:
        raise PermissionDenied
    return render(request, "accounts/student_dashboard.html")


@login_required
@require_safe
def admin_dashboard(request):
    if not request.user.is_staff:
        raise PermissionDenied
    return render(request, "accounts/admin_dashboard.html", {
        "student_count": User.objects.filter(is_staff=False).count(),
    })


@login_required
@require_safe
def profile(request):
    return render(request, "accounts/profile.html")


@login_required
@require_http_methods(["GET", "POST"])
def edit_profile(request):
    form = ProfileForm(request.POST if request.method == "POST" else None, instance=request.user)
    if request.method == "POST" and form.is_valid() and save_account_form(form):
        messages.success(request, "Profile updated.")
        return redirect("profile")
    if request.method == "POST":
        messages.error(request, "Profile could not be updated. Correct the errors below.")
    return render(request, "accounts/edit_profile.html", {"form": form})
