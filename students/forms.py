"""StudentProfile, Organization and Training ModelForms with server-side
validation (extension + size checks live here, not just in validators)."""

import re

from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from core.constants import PRODI_CHOICES, TRAINING_TYPE_CHOICES
from core.forms import TranslatedFormMixin
from core.validators import sanitize_filename, validate_upload
from students.models import Organization, StudentProfile, Training

NIM_PATTERN = re.compile(r"^\d{8,15}$")


class StudentProfileForm(TranslatedFormMixin, forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ["full_name", "nim", "prodi", "email", "phone", "bio", "photo"]
        labels = {
            "full_name": "student_full_name",
            "nim": "student_nim",
            "prodi": "student_prodi",
            "email": "student_email",
            "phone": "student_phone",
            "bio": "student_bio",
            "photo": "student_photo",
        }
        widgets = {
            "full_name": forms.TextInput(attrs={"class": "form-control"}),
            "nim": forms.TextInput(attrs={"class": "form-control", "inputmode": "numeric"}),
            "prodi": forms.Select(attrs={"class": "form-select"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "bio": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "photo": forms.ClearableFileInput(
                attrs={"class": "form-control", "accept": "image/png,image/jpeg"}
            ),
        }

    def __init__(self, *args, allow_nim_edit=False, **kwargs):
        super().__init__(*args, **kwargs)
        # NIM is immutable for students after creation so the public slug stays stable.
        if self.instance and self.instance.pk and not allow_nim_edit:
            self.fields["nim"].disabled = True

    def clean_nim(self):
        nim = self.cleaned_data["nim"].strip()
        if not NIM_PATTERN.match(nim):
            raise ValidationError(self.t("err_invalid_nim_format"))
        qs = StudentProfile.objects.filter(nim=nim)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError(self.t("err_duplicate_nim"))
        return nim

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        qs = StudentProfile.objects.filter(email__iexact=email)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError(self.t("err_duplicate_email"))
        return email

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if photo and isinstance(photo, UploadedFile):
            validate_upload(photo, ["jpg", "jpeg", "png"], max_size_mb=5, lang=self.lang)
            photo.name = sanitize_filename(photo.name)
        return photo


class AdminStudentCreateForm(TranslatedFormMixin, forms.ModelForm):
    """Admin form to create a new student User + StudentProfile atomically."""

    username = forms.CharField(
        label="auth_username",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    password = forms.CharField(
        label="auth_password",
        widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}),
    )

    class Meta:
        model = StudentProfile
        fields = ["full_name", "nim", "prodi", "email", "phone", "bio", "photo"]
        labels = StudentProfileForm.Meta.labels
        widgets = StudentProfileForm.Meta.widgets

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields = {
            "username": self.fields.pop("username"),
            "password": self.fields.pop("password"),
            **self.fields,
        }
        self.fields["password"].help_text = self.t("student_password_help")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError(self.t("err_duplicate_username"))
        return username

    def clean_password(self):
        password = self.cleaned_data["password"]
        validate_password(password)
        return password

    def clean_nim(self):
        nim = self.cleaned_data["nim"].strip()
        if not NIM_PATTERN.match(nim):
            raise ValidationError(self.t("err_invalid_nim_format"))
        if StudentProfile.objects.filter(nim=nim).exists():
            raise ValidationError(self.t("err_duplicate_nim"))
        return nim

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if StudentProfile.objects.filter(email__iexact=email).exists():
            raise ValidationError(self.t("err_duplicate_email"))
        return email

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if photo and isinstance(photo, UploadedFile):
            validate_upload(photo, ["jpg", "jpeg", "png"], max_size_mb=5, lang=self.lang)
            photo.name = sanitize_filename(photo.name)
        return photo

    def save(self, commit=True):
        with transaction.atomic():
            user = User.objects.create_user(
                username=self.cleaned_data["username"],
                email=self.cleaned_data["email"],
                password=self.cleaned_data["password"],
                first_name=self.cleaned_data["full_name"],
            )
            profile = super().save(commit=False)
            profile.user = user
            if commit:
                profile.save()
        return profile


class _AdminStudentSelectableMixin:
    """Adds a student selector field when used by an admin."""

    def _init_student_selector(self, is_admin):
        self.is_admin = is_admin
        if is_admin:
            self.fields["student"] = forms.ModelChoiceField(
                queryset=StudentProfile.objects.select_related("user").order_by("full_name"),
                label="student_selector",
                widget=forms.Select(attrs={"class": "form-select"}),
            )
            self.fields = {"student": self.fields.pop("student"), **self.fields}
            self.fields["student"].error_messages["required"] = self.t("form_required")
            if self.instance and self.instance.pk:
                self.fields["student"].initial = self.instance.student


class OrganizationForm(_AdminStudentSelectableMixin, TranslatedFormMixin, forms.ModelForm):
    class Meta:
        model = Organization
        fields = ["name", "position", "period_start", "period_end", "description"]
        labels = {
            "name": "organization_name",
            "position": "organization_position",
            "period_start": "organization_period_start",
            "period_end": "organization_period_end",
            "description": "organization_description",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "position": forms.TextInput(attrs={"class": "form-control"}),
            "period_start": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "period_end": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self._init_student_selector(is_admin)

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get("period_start")
        end = cleaned.get("period_end")
        if start and end and end < start:
            self.add_error("period_end", self.t("err_end_before_start"))
        return cleaned


class TrainingForm(_AdminStudentSelectableMixin, TranslatedFormMixin, forms.ModelForm):
    class Meta:
        model = Training
        fields = ["name", "jenis", "organizer", "date", "certificate_file"]
        labels = {
            "name": "training_name",
            "jenis": "training_type",
            "organizer": "training_organizer",
            "date": "training_date",
            "certificate_file": "training_certificate",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "jenis": forms.Select(attrs={"class": "form-select"}, choices=TRAINING_TYPE_CHOICES),
            "organizer": forms.TextInput(attrs={"class": "form-control"}),
            "date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "certificate_file": forms.ClearableFileInput(
                attrs={"class": "form-control", "accept": ".pdf,.jpg,.jpeg,.png"}
            ),
        }

    def __init__(self, *args, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self._init_student_selector(is_admin)

    def clean_certificate_file(self):
        certificate = self.cleaned_data.get("certificate_file")
        if certificate and isinstance(certificate, UploadedFile):
            validate_upload(certificate, ["pdf", "jpg", "jpeg", "png"], max_size_mb=5, lang=self.lang)
            certificate.name = sanitize_filename(certificate.name)
        return certificate
