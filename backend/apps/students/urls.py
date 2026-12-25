
from django.urls import path

from apps.students.views import (
    StudentListCreateView,
    StudentDetailView,
    StudentEnrollmentListCreateView,
    StudentEnrollmentDetailView,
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
]
