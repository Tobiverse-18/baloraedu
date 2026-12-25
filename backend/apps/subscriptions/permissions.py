from rest_framework.permissions import BasePermission

from apps.schools.models import SchoolMembership


class IsPlatformSuperAdmin(BasePermission):
    """
    Only an active Django Superuser can manage platform-wide
    subscription resources.
    """

    message = "Only the Balora Edu Super Admin can perform this action."

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.is_superuser
        )


class IsPlatformSuperAdminOrSchoolOwner(BasePermission):
    """
    Allows:
    - Platform Super Admins to access subscription information.
    - Active school owners to access their own school's subscription.

    School owners cannot access another school's subscription.
    """

    message = (
        "You must be a platform Super Admin or an active owner "
        "of this school to access this resource."
    )

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated or not user.is_active:
            return False

        if user.is_superuser:
            return True

        school_id = view.kwargs.get("school_id")

        if not school_id:
            return False

        return SchoolMembership.objects.filter(
            school_id=school_id,
            user=user,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        ).exists()

    def has_object_permission(self, request, view, obj):
        user = request.user

        if not user or not user.is_authenticated or not user.is_active:
            return False

        if user.is_superuser:
            return True

        school_id = getattr(obj, "school_id", None)

        if not school_id:
            return False

        return SchoolMembership.objects.filter(
            school_id=school_id,
            user=user,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        ).exists()