from django.urls import path

from students import views

app_name = "students"

urlpatterns = [
    path("", views.StudentListView.as_view(), name="student_list"),
    path("create/", views.StudentCreateView.as_view(), name="student_create"),
    path("profile/", views.MyProfileView.as_view(), name="my_profile"),
    path("profile/edit/", views.MyProfileUpdateView.as_view(), name="my_profile_edit"),
    path("<int:pk>/", views.StudentDetailView.as_view(), name="student_detail"),
    path("<int:pk>/edit/", views.StudentUpdateView.as_view(), name="student_edit"),
    path("<int:pk>/delete/", views.StudentDeleteView.as_view(), name="student_delete"),
    # Organizational experiences
    path("organizations/", views.OrganizationListView.as_view(), name="organization_list"),
    path("organizations/create/", views.OrganizationCreateView.as_view(), name="organization_create"),
    path("organizations/<int:pk>/edit/", views.OrganizationUpdateView.as_view(), name="organization_edit"),
    path("organizations/<int:pk>/delete/", views.OrganizationDeleteView.as_view(), name="organization_delete"),
    # Trainings & seminars
    path("trainings/", views.TrainingListView.as_view(), name="training_list"),
    path("trainings/create/", views.TrainingCreateView.as_view(), name="training_create"),
    path("trainings/<int:pk>/edit/", views.TrainingUpdateView.as_view(), name="training_edit"),
    path("trainings/<int:pk>/delete/", views.TrainingDeleteView.as_view(), name="training_delete"),
]
