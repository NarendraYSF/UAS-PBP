from django.urls import path

from core import views

app_name = "core"

urlpatterns = [
    path("switch-language/", views.switch_language, name="switch_language"),
    path("notifications/", views.notification_list, name="notification_list"),
    path("notifications/read-all/", views.mark_all_notifications_read, name="notification_read_all"),
    path("notifications/<int:pk>/read/", views.mark_notification_read, name="notification_read"),
    path("activity-logs/", views.ActivityLogListView.as_view(), name="activity_log_list"),
]
