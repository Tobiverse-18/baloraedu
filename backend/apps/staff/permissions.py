
from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.schools.permission_registry import SchoolPermissions
from apps.schools.permissions import HasSchoolPermission


class HasStaffPermission(BasePermission):
    """
    Controls access to staff management features within a school.

    GET, HEAD, OPTIONS:
        Requires STAFF_VIEW.

    POST, PUT, PATCH:
        Requires STAFF_MANAGE.

    DELETE:
        Not allowed.

    Uses the central school membership resolver and permission system.
    """

    message = "You do not have permission to access staff records."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not view.kwargs.get("school_id"):
            return False

        if request.method in SAFE_METHODS:
            required_permission = SchoolPermissions.STAFF_VIEW

        elif request.method in ("POST", "PUT", "PATCH"):
            required_permission = SchoolPermissions.STAFF_MANAGE

        else:
            return False

        view.required_school_permission = required_permission

        return HasSchoolPermission().has_permission(request, view)


class HasStaffDirectoryPermission(BasePermission):
    """
    Controls access to the staff directory.

    GET, HEAD, OPTIONS:
        Requires STAFF_DIRECTORY_VIEW.

    POST, PUT, PATCH:
        Requires STAFF_MANAGE.

    DELETE:
        Not allowed.
    """

    message = "You do not have permission to access the staff directory."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not view.kwargs.get("school_id"):
            return False

        if request.method in SAFE_METHODS:
            required_permission = SchoolPermissions.STAFF_DIRECTORY_VIEW

        elif request.method in ("POST", "PUT", "PATCH"):
            required_permission = SchoolPermissions.STAFF_MANAGE

        else:
            return False

        view.required_school_permission = required_permission

        return HasSchoolPermission().has_permission(request, view)
