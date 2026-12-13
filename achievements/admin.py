from django.contrib import admin

from achievements.models import Achievement, AchievementDocument, AchievementPhoto


class AchievementDocumentInline(admin.TabularInline):
    model = AchievementDocument
    extra = 0


class AchievementPhotoInline(admin.TabularInline):
    model = AchievementPhoto
    extra = 0


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ("name", "student", "category", "level", "year", "status", "verified_by")
    list_filter = ("status", "category", "level", "year")
    search_fields = ("name", "organizer", "student__full_name", "student__nim")
    inlines = [AchievementDocumentInline, AchievementPhotoInline]


@admin.register(AchievementDocument)
class AchievementDocumentAdmin(admin.ModelAdmin):
    list_display = ("achievement", "caption", "file", "uploaded_at")


@admin.register(AchievementPhoto)
class AchievementPhotoAdmin(admin.ModelAdmin):
    list_display = ("achievement", "caption", "image", "uploaded_at")
