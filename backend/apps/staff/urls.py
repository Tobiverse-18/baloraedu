from django.urls import path

from apps.staff.views import (
    ClassTeacherAssignmentDetailView,
    ClassTeacherAssignmentListCreateView,
    StaffDepartmentDetailView,
    StaffDepartmentListCreateView,
    StaffProfileDetailView,
    StaffProfileListCreateView,
    StaffProfileRoleManagementView,
    SubjectTeacherAssignmentDetailView,
    SubjectTeacherAssignmentListCreateView,
    StaffProfileRemovalView,
    FormerStaffListView,
    StaffProfileRestoreView,
)


urlpatterns = [
    # Departments
    path(
        "departments/",
        StaffDepartmentListCreateView.as_view(),
        name="staff-department-list-create",
    ),
    path(
        "departments/<uuid:department_id>/",
        StaffDepartmentDetailView.as_view(),
        name="staff-department-detail",
    ),

    # Staff profiles
    path(
        "profiles/",
        StaffProfileListCreateView.as_view(),
        name="staff-profile-list-create",
    ),
    path(
        "profiles/<uuid:staff_id>/",
        StaffProfileDetailView.as_view(),
        name="staff-profile-detail",
    ),

    # Class teacher assignments
    path(
        "class-teacher-assignments/",
        ClassTeacherAssignmentListCreateView.as_view(),
        name="class-teacher-assignment-list-create",
    ),
    path(
        "class-teacher-assignments/<uuid:assignment_id>/",
        ClassTeacherAssignmentDetailView.as_view(),
        name="class-teacher-assignment-detail",
    ),

    # Subject teacher assignments
    path(
        "subject-teacher-assignments/",
        SubjectTeacherAssignmentListCreateView.as_view(),
        name="subject-teacher-assignment-list-create",
    ),
    path(
        "subject-teacher-assignments/<uuid:assignment_id>/",
        SubjectTeacherAssignmentDetailView.as_view(),
        name="subject-teacher-assignment-detail",
    ),
    path(
        "profiles/<uuid:staff_id>/roles/",
        StaffProfileRoleManagementView.as_view(),
        name="staff-profile-role-management",
    ),
    path(
        "profiles/<uuid:staff_id>/remove/",
        StaffProfileRemovalView.as_view(),
        name="staff-profile-remove",
    ),
    path(
        "profiles/former/",
        FormerStaffListView.as_view(),
        name="staff-former-list",
    ),
    path(
        "profiles/<uuid:staff_id>/restore/",
        StaffProfileRestoreView.as_view(),
        name="staff-profile-restore",
    ),
]