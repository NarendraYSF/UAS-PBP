"""Achievement forms with server-side file validation and admin-aware
student selection."""

from django import forms
from django.core.files.uploadedfile import UploadedFile

from achievements.models import Achievement, AchievementDocument, AchievementPhoto
from core.constants import ACHIEVEMENT_CATEGORY_CHOICES, ACHIEVEMENT_LEVEL_CHOICES
from core.forms import MultipleFileField, TranslatedFormMixin
from core.validators import sanitize_filename, validate_upload
from students.models import StudentProfile


class AchievementForm(TranslatedFormMixin, forms.ModelForm):
    initial_document = forms.FileField(
        required=False,
        label="achievement_upload_document",
        widget=forms.ClearableFileInput(
            attrs={"class": "form-control", "accept": ".pdf,.jpg,.jpeg,.png"}
        ),
    )

    class Meta:
        model = Achievement
        fields = ["name", "category", "level", "organizer", "event_date", "year", "rank", "description"]
        labels = {
            "name": "achievement_name",
            "category": "achievement_category",
            "level": "achievement_level",
            "organizer": "achievement_organizer",
            "event_date": "achievement_event_date",
            "year": "achievement_year",
            "rank": "achievement_rank",
            "description": "achievement_description",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "category": forms.Select(attrs={"class": "form-select"}, choices=ACHIEVEMENT_CATEGORY_CHOICES),
            "level": forms.Select(attrs={"class": "form-select"}, choices=ACHIEVEMENT_LEVEL_CHOICES),
            "organizer": forms.TextInput(attrs={"class": "form-control"}),
            "event_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "year": forms.NumberInput(attrs={"class": "form-control", "min": 2000, "max": 2100}),
            "rank": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }

    def __init__(self, *args, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.is_admin = is_admin
        if is_admin:
            # Admins manage all data: allow picking the owning student.
            self.fields["student"] = forms.ModelChoiceField(
                queryset=StudentProfile.objects.select_related("user").order_by("full_name"),
                label="student_selector",
                widget=forms.Select(attrs={"class": "form-select"}),
            )
            self.fields = {
                "student": self.fields.pop("student"),
                **self.fields,
            }
            self.fields["student"].error_messages["required"] = self.t("form_required")
            if self.instance and self.instance.pk:
                self.fields["student"].initial = self.instance.student

    def clean_initial_document(self):
        file = self.cleaned_data.get("initial_document")
        if file and isinstance(file, UploadedFile):
            validate_upload(file, ["pdf", "jpg", "jpeg", "png"], max_size_mb=5, lang=self.lang)
            file.name = sanitize_filename(file.name)
        return file

    def clean_year(self):
        year = self.cleaned_data["year"]
        if year < 2000 or year > 2100:
            raise forms.ValidationError(self.t("err_invalid_year"))
        return year

    def clean(self):
        cleaned = super().clean()
        event_date = cleaned.get("event_date")
        year = cleaned.get("year")
        if event_date and year and event_date.year != year:
            self.add_error("event_date", self.t("err_event_date_year_mismatch"))
        return cleaned


class AchievementDocumentForm(TranslatedFormMixin, forms.ModelForm):
    class Meta:
        model = AchievementDocument
        fields = ["file", "caption"]
        labels = {"file": "field_file", "caption": "field_caption"}
        widgets = {
            "file": forms.ClearableFileInput(attrs={"class": "form-control", "accept": ".pdf,.jpg,.jpeg,.png"}),
            "caption": forms.TextInput(attrs={"class": "form-control"}),
        }

    def clean_file(self):
        file = self.cleaned_data.get("file")
        if file and isinstance(file, UploadedFile):
            validate_upload(file, ["pdf", "jpg", "jpeg", "png"], max_size_mb=5, lang=self.lang)
            file.name = sanitize_filename(file.name)
        return file


class AchievementPhotoForm(TranslatedFormMixin, forms.ModelForm):
    class Meta:
        model = AchievementPhoto
        fields = ["image", "caption"]
        labels = {"image": "field_image", "caption": "field_caption"}
        widgets = {
            "image": forms.ClearableFileInput(attrs={"class": "form-control", "accept": "image/png,image/jpeg"}),
            "caption": forms.TextInput(attrs={"class": "form-control"}),
        }

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and isinstance(image, UploadedFile):
            validate_upload(image, ["jpg", "jpeg", "png"], max_size_mb=5, lang=self.lang)
            image.name = sanitize_filename(image.name)
        return image


class PhotoMultiUploadForm(TranslatedFormMixin, forms.Form):
    """Multiple documentation photos in one request."""

    images = MultipleFileField(
        required=False,
        label="achievement_upload_photo",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["images"].widget.attrs.update(
            {"class": "form-control", "accept": "image/png,image/jpeg"}
        )

    def clean_images(self):
        images = [img for img in (self.cleaned_data.get("images") or []) if img]
        for image in images:
            validate_upload(image, ["jpg", "jpeg", "png"], max_size_mb=5, lang=self.lang)
            image.name = sanitize_filename(image.name)
        return images
