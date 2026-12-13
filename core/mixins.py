"""Reusable permission mixins/decorators applied to views across apps.

These enforce the two roles in the system: Admin (is_staff) and Mahasiswa
(everyone else). They exist in `core` so every app can depend on them
without importing from each other.
"""

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Restricts a class-based view to staff/admin users only."""

    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        raise PermissionDenied("Admin access required.")


class OwnerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Restricts access to the object's owner, or any admin.

    Subclasses must implement `get_owner_user(obj)` returning the User that
    owns the object the view operates on. This prevents IDOR: a student
    cannot view/edit another student's data by guessing/changing the URL.
    """

    def get_owner_user(self, obj):  # pragma: no cover - overridden by subclasses
        raise NotImplementedError("Subclasses must implement get_owner_user().")

    def test_func(self):
        user = self.request.user
        if not user.is_authenticated:
            return False
        if user.is_staff:
            return True
        obj = self.get_object()
        return self.get_owner_user(obj) == user

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        raise PermissionDenied("You do not have access to this resource.")


def admin_required(view_func):
    """Function-based view decorator mirroring AdminRequiredMixin."""

    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login

            return redirect_to_login(request.get_full_path())
        if not request.user.is_staff:
            raise PermissionDenied("Admin access required.")
        return view_func(request, *args, **kwargs)

    return wrapper
