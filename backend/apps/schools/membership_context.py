
from rest_framework.exceptions import APIException, NotFound, PermissionDenied

from .models import School, SchoolMembership


class SchoolRoleSelectionRequired(APIException):
    status_code = 409
    default_code = "school_role_selection_required"
    default_detail = {
        "code": "school_role_selection_required",
        "message": "Select a role to access this school workspace.",
    }


class SchoolMembershipResolverError(PermissionDenied):
    default_code = "school_membership_required"


def resolve_school_membership(request, school_id):
    """
    Resolve the authenticated user's active membership
    for a specific school.

    Role selection:
        - One active membership: select it automatically.
        - Multiple active memberships: require X-School-Role.
        - Supplied role: validate against the user's active
          memberships in the requested school.

    The selected membership is attached to request as
    request.school_membership.

    School status is checked here so suspended and archived
    schools cannot be accessed through this resolver.
    """

    if not request.user or not request.user.is_authenticated:
        raise SchoolMembershipResolverError(
            "Authentication is required."
        )

    if not school_id:
        raise SchoolMembershipResolverError(
            "A school identifier is required."
        )

    school = School.objects.filter(pk=school_id).first()

    if school is None:
        raise NotFound("The requested school does not exist.")

    if school.status in (
        School.Status.SUSPENDED,
        School.Status.ARCHIVED,
    ):
        raise SchoolMembershipResolverError(
            "Access to this school is restricted."
        )

    memberships = SchoolMembership.objects.filter(
        school=school,
        user=request.user,
        status=SchoolMembership.Status.ACTIVE,
    ).select_related("school", "user")

    selected_role = request.headers.get("X-School-Role")

    if selected_role is not None:
        selected_role = selected_role.strip()

        valid_roles = {
            value for value, label in SchoolMembership.Role.choices
        }

        if not selected_role or selected_role not in valid_roles:
            raise SchoolMembershipResolverError(
                "The selected school role is invalid."
            )

        membership = memberships.filter(
            role=selected_role,
        ).first()

        if membership is None:
            raise SchoolMembershipResolverError(
                "You do not have an active membership with this role "
                "in the requested school."
            )

    else:
        membership_count = memberships.count()

        if membership_count == 0:
            raise SchoolMembershipResolverError(
                "You do not have an active membership in this school."
            )

        if membership_count > 1:
            raise SchoolRoleSelectionRequired()

        membership = memberships.first()

    request.school = school
    request.school_membership = membership

    return membership
