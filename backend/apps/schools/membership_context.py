from django.db.models import Exists, OuterRef, Q
from rest_framework.exceptions import APIException, NotFound, PermissionDenied

from .models import School, SchoolMembership


# These roles represent employees whose school access depends
# on having an active StaffProfile.
EMPLOYEE_MEMBERSHIP_ROLES = (
    SchoolMembership.Role.HEADMASTER,
    SchoolMembership.Role.HEADMISTRESS,
    SchoolMembership.Role.HEAD_OF_SCHOOL,
    SchoolMembership.Role.PRINCIPAL,
    SchoolMembership.Role.VICE_PRINCIPAL,
    SchoolMembership.Role.IT_ADMINISTRATOR,
    SchoolMembership.Role.ACCOUNTANT,
    SchoolMembership.Role.TEACHER,
    SchoolMembership.Role.STAFF,
)


class SchoolRoleSelectionRequired(APIException):
    status_code = 409
    default_code = "school_role_selection_required"
    default_detail = {
        "code": "school_role_selection_required",
        "message": "Select a role to access this school workspace.",
    }


class SchoolMembershipResolverError(PermissionDenied):
    default_code = "school_membership_required"


def get_accessible_school_memberships(user, school=None):
    """
    Return active memberships the user is currently allowed to use.

    Employee roles require a matching active StaffProfile in the
    same school. Non-employee roles are not affected by employment
    status.
    """
    # Import locally to avoid creating an unnecessary model import
    # dependency while the schools and staff apps are loading.
    from apps.staff.models import StaffProfile

    active_staff_profile = StaffProfile.objects.filter(
        school_id=OuterRef("school_id"),
        user_id=OuterRef("user_id"),
        status=StaffProfile.Status.ACTIVE,
    )

    memberships = SchoolMembership.objects.filter(
        user=user,
        status=SchoolMembership.Status.ACTIVE,
    )

    if school is not None:
        memberships = memberships.filter(school=school)

    return (
        memberships
        .annotate(
            has_active_staff_profile=Exists(active_staff_profile),
        )
        .filter(
            ~Q(role__in=EMPLOYEE_MEMBERSHIP_ROLES)
            | Q(has_active_staff_profile=True)
        )
    )


def resolve_school_membership(request, school_id):
    """
    Resolve the authenticated user's accessible membership
    for a specific school.

    Role selection:
        - One accessible membership: select it automatically.
        - Multiple accessible memberships: require X-School-Role.
        - Supplied role: validate against accessible memberships.

    The selected membership is attached to request as
    request.school_membership.

    Employee roles require an active StaffProfile.
    School status is also checked here.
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

    memberships = (
        get_accessible_school_memberships(
            request.user,
            school=school,
        )
        .select_related("school", "user")
    )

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