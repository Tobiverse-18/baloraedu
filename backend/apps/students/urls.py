
from django.urls import path

from apps.students.views import (
    StudentListCreateView,
    StudentDetailView,
    StudentEnrollmentListCreateView,
    StudentEnrollmentDetailView,
    StudentDashboardView,
    StudentRemovalView,
    FormerStudentListView,
    StudentRestoreView,
    StudentSchoolBrandingView,
    StudentSelfProfileView,
)

urlpatterns = [
    path(
        "",
        StudentListCreateView.as_view(),
        name="student-list-create",
    ),
    path(
        "<uuid:student_id>/",
        StudentDetailView.as_view(),
        name="student-detail",
    ),
    path(
        "enrollments/",
        StudentEnrollmentListCreateView.as_view(),
        name="student-enrollment-list-create",
    ),
    path(
        "enrollments/<uuid:enrollment_id>/",
        StudentEnrollmentDetailView.as_view(),
        name="student-enrollment-detail",
    ),
    path(
        "me/",
        StudentDashboardView.as_view(),
        name="student-dashboard",
    ),
    path(
        "<uuid:student_id>/remove/",
        StudentRemovalView.as_view(),
        name="student-remove",
    ),
    path(
        "former/",
        FormerStudentListView.as_view(),
        name="student-former-list",
    ),
    path(
        "<uuid:student_id>/restore/",
        StudentRestoreView.as_view(),
        name="student-restore",
    ),
    path(
        "branding/",
        StudentSchoolBrandingView.as_view(),
        name="student-school-branding",
    ),
    path(
        "me/profile/",
        StudentSelfProfileView.as_view(),
        name="student-self-profile",
    ),
]
