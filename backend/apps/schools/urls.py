from django.urls import include, path

from .dashboard_views import SchoolDashboardView
from .views import (
    SchoolRegistrationView,
    UserSchoolMembershipListView,
    SchoolWorkspaceView,
    SchoolMemberPermissionListCreateView,
    SchoolMemberPermissionDetailView,
    MySchoolPermissionsView,
    SchoolInvitationListCreateView,
    ParentRegistrationView,
    SchoolInvitationRevokeView,
    AcceptSchoolInvitationView,
    SchoolMembershipApplicationCreateView,
    SchoolMembershipApplicationManagementView,
    MySchoolMembershipApplicationListView,
    PublicSchoolDetailView,
    MySchoolAccessStatusView,
    SchoolBrandingView,
)


urlpatterns = [
    # School registration and workspaces
    path(
        "register/",
        SchoolRegistrationView.as_view(),
        name="school-register",
    ),
    path(
        "my-schools/",
        UserSchoolMembershipListView.as_view(),
        name="my-schools",
    ),
    path(
        "<uuid:school_id>/workspace/",
        SchoolWorkspaceView.as_view(),
        name="school_workspace",
    ),

    # Member permissions
    path(
        "<uuid:school_id>/members/<uuid:membership_id>/permissions/",
        SchoolMemberPermissionListCreateView.as_view(),
        name="school_member_permissions",
    ),
    path(
        "<uuid:school_id>/members/<uuid:membership_id>/permissions/<str:permission>/",
        SchoolMemberPermissionDetailView.as_view(),
        name="school_member_permission_detail",
    ),
    path(
        "<uuid:school_id>/my-permissions/",
        MySchoolPermissionsView.as_view(),
        name="my_school_permissions",
    ),

    # Membership applications
    path(
        "<uuid:school_id>/applications/",
        SchoolMembershipApplicationCreateView.as_view(),
        name="school_membership_applications",
    ),
    path(
        "<uuid:school_id>/applications/manage/",
        SchoolMembershipApplicationManagementView.as_view(),
        name="school_membership_applications_manage",
    ),

    # Invitations
    path(
        "invitations/accept/",
        AcceptSchoolInvitationView.as_view(),
        name="accept_school_invitation",
    ),
    path(
        "<uuid:school_id>/invitations/",
        SchoolInvitationListCreateView.as_view(),
        name="school_invitations",
    ),
    path(
        "<uuid:school_id>/invitations/<uuid:invitation_id>/",
        SchoolInvitationRevokeView.as_view(),
        name="school_invitation_revoke",
    ),

    # Dashboard
    path(
        "<uuid:school_id>/dashboard/",
        SchoolDashboardView.as_view(),
        name="school-dashboard",
    ),

    # School modules
    path(
        "<uuid:school_id>/students/",
        include("apps.students.urls"),
    ),
    path(
        "<uuid:school_id>/guardians/",
        include("apps.students.guardian_urls"),
    ),
    path(
        "<uuid:school_id>/staff/",
        include("apps.staff.urls"),
    ),
    path(
        "<uuid:school_id>/timetables/",
        include("apps.timetables.urls"),
    ),
    path(
        "<uuid:school_id>/academics/",
        include("apps.academics.urls"),
    ),
    path(
        "<uuid:school_id>/attendance/",
        include("apps.attendance.urls"),
    ),
    path(
        "<uuid:school_id>/calendar/",
        include("apps.school_calendar.urls"),
    ),
    path(
        "applications/",
        MySchoolMembershipApplicationListView.as_view(),
        name="my-school-membership-applications",
    ),
    path(
        "public/<slug:slug>/",
        PublicSchoolDetailView.as_view(),
        name="public-school-detail",
    ),
    path(
        "<uuid:school_id>/my-access-status/",
        MySchoolAccessStatusView.as_view(),
        name="my-school-access-status",
    ),
    path(
        "<uuid:school_id>/branding/",
        SchoolBrandingView.as_view(),
        name="school-branding",
    ),
    path(
        "<uuid:school_id>/parent-registration/",
        ParentRegistrationView.as_view(),
        name="parent-registration",
    ),
    path(
        "<uuid:school_id>/assignments/",
        include("apps.assignments.urls"),
    ),
]