from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.schools.models import SchoolMembership
from apps.schools.permission_registry import SchoolPermissions
from apps.schools.permissions import (
    HasSchoolPermission,
    IsActiveSchoolMember,
)


class HasStudentPermission(BasePermission):
    """
    Controls access to student records within a school.

    Teachers are denied student management access regardless
    of custom permissions.
    """

    message = "You do not have permission to access student records."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not view.kwargs.get("school_id"):
            return False

        if request.method in SAFE_METHODS:
            required_permission = SchoolPermissions.STUDENTS_VIEW
        elif request.method in ("POST", "PUT", "PATCH"):
            required_permission = SchoolPermissions.STUDENTS_MANAGE
        else:
            return False

        view.required_school_permission = required_permission

        if not HasSchoolPermission().has_permission(request, view):
            return False

        membership = getattr(request, "school_membership", None)

        if membership is None:
            return False

        if membership.role == SchoolMembership.Role.TEACHER:
            return False

        return True



from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.schools.models import SchoolMembership
from apps.schools.permission_registry import SchoolPermissions
from apps.schools.permissions import (
    HasSchoolPermission,
    IsActiveSchoolMember,
)


class HasGuardianPermission(BasePermission):
    """
    Controls access to guardian records within a school.

    Parents have read-only access to their own guardian profile.
    Students and teachers have no access.
    """

    message = "You do not have permission to access guardian records."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not view.kwargs.get("school_id"):
            return False

        # Resolve and validate the explicitly selected membership first.
        if not IsActiveSchoolMember().has_permission(request, view):
            return False

        membership = getattr(request, "school_membership", None)

        if membership is None:
            return False

        # Parents retain read-only access to their own guardian profile.
        if membership.role == SchoolMembership.Role.PARENT:
            return request.method in SAFE_METHODS

        if membership.role in (
            SchoolMembership.Role.STUDENT,
            SchoolMembership.Role.TEACHER,
        ):
            return False

        if request.method in SAFE_METHODS:
            required_permission = SchoolPermissions.GUARDIANS_VIEW
        elif request.method in ("POST", "PUT", "PATCH"):
            required_permission = SchoolPermissions.GUARDIANS_MANAGE
        else:
            return False

        view.required_school_permission = required_permission

        return HasSchoolPermission().has_permission(request, view)


class HasStudentGuardianPermission(BasePermission):
    """
    Controls access to student-guardian relationships.

    Parents have read-only access to their own relationships.
    Students and teachers have no access.
    DELETE is not supported.
    """

    message = (
        "You do not have permission to access student-guardian relationships."
    )

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not view.kwargs.get("school_id"):
            return False

        # Resolve and validate the explicitly selected membership first.
        if not IsActiveSchoolMember().has_permission(request, view):
            return False

        membership = getattr(request, "school_membership", None)

        if membership is None:
            return False

        if membership.role in (
            SchoolMembership.Role.TEACHER,
            SchoolMembership.Role.STUDENT,
        ):
            return False

        # Parents may only read; queryset filtering limits them to
        # relationships connected to their own Guardian profile.
        if membership.role == SchoolMembership.Role.PARENT:
            return request.method in SAFE_METHODS

        if request.method in SAFE_METHODS:
            required_permission = SchoolPermissions.GUARDIANS_VIEW
        elif request.method in ("POST", "PUT", "PATCH"):
            required_permission = SchoolPermissions.GUARDIANS_MANAGE
        else:
            return False

        view.required_school_permission = required_permission

        return HasSchoolPermission().has_permission(request, view)
