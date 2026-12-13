from django.contrib import admin

from students.models import Organization, StudentProfile, Training


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "nim", "prodi", "email", "created_at")
    list_filter = ("prodi",)
    search_fields = ("full_name", "nim", "email")
    prepopulated_fields = {"slug": ("full_name", "nim")}
    readonly_fields = ("created_at", "updated_at")


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "position", "student", "period_start", "period_end")
    search_fields = ("name", "position", "student__full_name", "student__nim")


@admin.register(Training)
class TrainingAdmin(admin.ModelAdmin):
    list_display = ("name", "jenis", "organizer", "student", "date")
    list_filter = ("jenis",)
    search_fields = ("name", "organizer", "student__full_name", "student__nim")
