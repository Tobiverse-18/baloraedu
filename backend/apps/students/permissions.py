from rest_framework.permissions import BasePermission, SAFE_METHODS

from rest_framework.exceptions import PermissionDenied
from apps.students.models import Student

from apps.schools.models import SchoolMembership
from apps.schools.permission_registry import SchoolPermissions
from apps.schools.permissions import (
    HasSchoolPermission,
    IsActiveSchoolMember,
)


class HasStudentPermission(BasePermission):
    """
    Controls access to student records within a school.

    Staff can view and manage student records according to
    their effective school permissions.

    Parents and students have read-only access.
    """

    message = "You do not have permission to access student records."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not view.kwargs.get("school_id"):
            return False

        if not IsActiveSchoolMember().has_permission(request, view):
            return False

        membership = getattr(request, "school_membership", None)

        if membership is None:
            return False

        if membership.role in (
            SchoolMembership.Role.PARENT,
            SchoolMembership.Role.STUDENT,
        ):
            if request.method not in SAFE_METHODS:
                return False

        if request.method in SAFE_METHODS:
            required_permission = SchoolPermissions.STUDENTS_VIEW
        elif request.method in ("POST", "PUT", "PATCH"):
            required_permission = SchoolPermissions.STUDENTS_MANAGE
        else:
            return False

        view.required_school_permission = required_permission

        return HasSchoolPermission().has_permission(request, view)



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

def ensure_active_student_profile(user, school):
    """
    Prevent students with non-active profiles from accessing
    their school's student portal.

    Returns the profile if it exists. Leaves missing-profile
    handling to the calling view.
    """
    student = Student.objects.filter(
        school=school,
        user=user,
    ).first()

    if (
        student is not None
        and student.status != Student.Status.ACTIVE
    ):
        raise PermissionDenied(
            "Your student account is not active in this school. "
            "Please contact the school administration."
        )

    return student