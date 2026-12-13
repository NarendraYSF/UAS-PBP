from django.contrib import admin

from core.models import ActivityLog, Bookmark, Notification


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "object_type", "object_id")
    list_filter = ("action", "object_type")
    search_fields = ("object_repr", "summary")
    readonly_fields = [f.name for f in ActivityLog._meta.fields]
    ordering = ("-created_at",)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "message", "type", "is_read", "created_at")
    list_filter = ("type", "is_read")
    search_fields = ("message",)


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ("user", "student", "created_at")
