"""Registration form. Only creates Mahasiswa accounts — Admin accounts are
created via `createsuperuser` or the `seed_demo` management command.
"""

import re

from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from core.constants import PRODI_CHOICES
from core.forms import TranslatedFormMixin
from students.models import StudentProfile

NIM_PATTERN = re.compile(r"^\d{8,15}$")


class RegisterForm(TranslatedFormMixin, forms.Form):
    """Collects account credentials plus the minimum profile data needed to
    create a usable StudentProfile in one step."""

    username = forms.CharField(
        label="auth_username",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "username"}),
    )
    email = forms.EmailField(
        label="auth_email",
        widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}),
    )
    full_name = forms.CharField(
        label="auth_full_name",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    nim = forms.CharField(
        label="auth_nim",
        max_length=20,
        widget=forms.TextInput(attrs={"class": "form-control", "inputmode": "numeric"}),
    )
    prodi = forms.ChoiceField(
        label="auth_prodi",
        choices=PRODI_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    password1 = forms.CharField(
        label="auth_password",
        widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="auth_password_confirm",
        widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}),
    )

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError(self.t("err_duplicate_username"))
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if StudentProfile.objects.filter(email__iexact=email).exists():
            raise ValidationError(self.t("err_duplicate_email"))
        return email

    def clean_nim(self):
        nim = self.cleaned_data["nim"].strip()
        if not NIM_PATTERN.match(nim):
            raise ValidationError(self.t("err_invalid_nim_format"))
        if StudentProfile.objects.filter(nim=nim).exists():
            raise ValidationError(self.t("err_duplicate_nim"))
        return nim

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", self.t("err_password_mismatch"))
        if p1:
            from django.contrib.auth.password_validation import validate_password

            try:
                validate_password(p1)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self):
        """Create the User and linked StudentProfile atomically enough for
        this simple flow (User save followed by profile save)."""
        from django.db import transaction

        data = self.cleaned_data
        with transaction.atomic():
            user = User.objects.create_user(
                username=data["username"],
                email=data["email"],
                password=data["password1"],
            )
            user.first_name = data["full_name"]
            user.save(update_fields=["first_name"])
            StudentProfile.objects.create(
                user=user,
                full_name=data["full_name"],
                nim=data["nim"],
                prodi=data["prodi"],
                email=data["email"],
            )
        return user
