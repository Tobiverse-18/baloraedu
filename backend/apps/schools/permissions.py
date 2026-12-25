
from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission

from .membership_context import (
    SchoolMembershipResolverError,
    SchoolRoleSelectionRequired,
    resolve_school_membership,
)
from .models import School, SchoolMembership
from .role_permissions import ROLE_PERMISSIONS


def get_selected_membership(request, view):
    """
    Resolve and return the authenticated user's selected
    membership for the school in the current request.

    A user with multiple active roles must explicitly select
    one using the X-School-Role request header.

    Role-selection errors are allowed to propagate so the
    frontend receives the appropriate 409 response.
    """

    school_id = view.kwargs.get("school_id")

    if not school_id:
        return None

    try:
        return resolve_school_membership(
            request,
            school_id,
        )

    except SchoolRoleSelectionRequired:
        raise

    except (SchoolMembershipResolverError, NotFound):
        return None


class IsActiveSchoolMember(BasePermission):
    """
    Allows access only to authenticated users whose selected
    membership is active in an active school.

    Used for normal school operations.
    """

    message = "You do not have active access to this school."

    def has_permission(self, request, view):

        if not request.user or not request.user.is_authenticated:
            return False

        membership = get_selected_membership(request, view)

        if membership is None:
            return False

        return membership.school.status == School.Status.ACTIVE


class IsSchoolManagementMember(BasePermission):
    """
    Allows authenticated, active school members to access
    school management features.

    Active schools:
        Active members can proceed to further role checks.

    Pending schools:
        Only the school owner can proceed.

    Suspended and archived schools:
        Access is denied.

    The selected membership is always taken from the
    central membership resolver.
    """

    message = "You do not have permission to manage this school."

    def has_permission(self, request, view):

        if not request.user or not request.user.is_authenticated:
            return False

        membership = get_selected_membership(request, view)

        if membership is None:
            return False

        school_status = membership.school.status

        if school_status == School.Status.ACTIVE:
            return True

        if school_status == School.Status.PENDING:
            return (
                membership.role
                == SchoolMembership.Role.SCHOOL_OWNER
            )

        return False


class HasSchoolRole(IsSchoolManagementMember):
    """
    Allows access based on the selected membership's role.

    Pending schools remain restricted to school owners.
    Roles belonging to other memberships are never considered.
    """

    message = (
        "Your school role does not have permission "
        "to perform this action."
    )

    def has_permission(self, request, view):

        if not super().has_permission(request, view):
            return False

        membership = getattr(
            request,
            "school_membership",
            None,
        )

        if membership is None:
            return False

        required_roles = getattr(
            view,
            "required_school_roles",
            (),
        )

        if not required_roles:
            return False

        return membership.role in required_roles


class HasSchoolPermission(IsActiveSchoolMember):
    """
    Checks whether the selected active school membership
    has permission to access a specific school feature.

    Permission priority:

        1. School Owner receives full access.
        2. Explicit custom permission overrides the default.
        3. Otherwise, use the selected role's default permissions.

    Custom permissions belong to individual memberships.
    Permissions are never merged across multiple roles.

    This permission is strictly restricted to active schools.
    """

    message = "You do not have permission to access this feature."

    def has_permission(self, request, view):

        if not super().has_permission(request, view):
            return False

        required_permission = getattr(
            view,
            "required_school_permission",
            None,
        )

        if not required_permission:
            return False

        membership = getattr(
            request,
            "school_membership",
            None,
        )

        if membership is None:
            return False

        # School Owners retain full access.
        if membership.role == SchoolMembership.Role.SCHOOL_OWNER:
            return True

        # Explicit custom permission takes priority.
        custom_permission = membership.custom_permissions.filter(
            permission=required_permission,
        ).only("is_granted").first()

        if custom_permission is not None:
            return custom_permission.is_granted

        # Fall back to the selected membership's default role permissions.
        user_permissions = ROLE_PERMISSIONS.get(
            membership.role,
            set(),
        )

        return required_permission in user_permissions
