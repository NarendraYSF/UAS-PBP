from django.urls import path

from achievements import views

app_name = "achievements"

urlpatterns = [
    path("", views.AchievementListView.as_view(), name="achievement_list"),
    path("create/", views.AchievementCreateView.as_view(), name="achievement_create"),
    path("export/excel/", views.export_achievements_excel, name="export_excel"),
    path("verification/", views.VerificationQueueView.as_view(), name="verification_queue"),
    path("<int:pk>/", views.AchievementDetailView.as_view(), name="achievement_detail"),
    path("<int:pk>/edit/", views.AchievementUpdateView.as_view(), name="achievement_update"),
    path("<int:pk>/delete/", views.AchievementDeleteView.as_view(), name="achievement_delete"),
    path("<int:pk>/verify/", views.verify_achievement, name="achievement_verify"),
    path("<int:pk>/documents/add/", views.document_add, name="document_add"),
    path("<int:pk>/documents/<int:doc_pk>/delete/", views.document_delete, name="document_delete"),
    path("<int:pk>/photos/add/", views.photo_add, name="photo_add"),
    path("<int:pk>/photos/<int:photo_pk>/delete/", views.photo_delete, name="photo_delete"),
]
