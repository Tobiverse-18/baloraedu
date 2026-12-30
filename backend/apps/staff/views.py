from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.schools.permissions import (
    IsActiveSchoolMember,
    IsSchoolOwnerOrITAdministrator,
)
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import AcademicSession, SchoolClass, Subject
from apps.schools.models import School, SchoolMembership

from apps.staff.models import (
    ClassTeacherAssignment,
    StaffDepartment,
    StaffProfile,
    SubjectTeacherAssignment,
)

from apps.staff.permissions import (
    HasStaffDirectoryPermission,
    HasStaffPermission,
)

from apps.staff.serializers import (
    ClassTeacherAssignmentSerializer,
    StaffDepartmentSerializer,
    StaffProfileSerializer,
    SubjectTeacherAssignmentSerializer,
)


class StaffSchoolQuerysetMixin:
    """
    Shared school-scoping and membership logic for Staff API views.
    """

    def get_school(self):
        if not hasattr(self, "_staff_school"):
            self._staff_school = get_object_or_404(
                School,
                id=self.kwargs["school_id"],
                status=School.Status.ACTIVE,
            )

        return self._staff_school

    def get_membership(self):
        if not hasattr(self, "_staff_membership"):
            membership = getattr(
                self.request,
                "school_membership",
                None,
            )

            school = self.get_school()

            if (
                membership is None
                or membership.school_id != school.id
                or membership.user_id != self.request.user.id
                or membership.status != SchoolMembership.Status.ACTIVE
            ):
                from rest_framework.exceptions import PermissionDenied

                raise PermissionDenied(
                    "You do not have an active selected membership in this school."
                )

            self._staff_membership = membership

        return self._staff_membership


    def get_department_queryset(self):
        return StaffDepartment.objects.filter(
            school=self.get_school(),
        ).select_related(
            "school",
        )

    def get_staff_profile_queryset(self):
        return StaffProfile.objects.filter(
            school=self.get_school(),
        ).select_related(
            "school",
            "department",
            "user",
        )

    def get_class_teacher_assignment_queryset(self):
        return ClassTeacherAssignment.objects.filter(
            school=self.get_school(),
        ).select_related(
            "school",
            "staff",
            "school_class",
            "session",
        )

    def get_subject_teacher_assignment_queryset(self):
        return SubjectTeacherAssignment.objects.filter(
            school=self.get_school(),
        ).select_related(
            "school",
            "staff",
            "subject",
            "school_class",
            "session",
        )

    def apply_assignment_filters(self, queryset, include_subject=False):
        """
        Apply filters only when the referenced records belong
        to the current school.
        """

        filter_fields = {
            "session": (
                "session_id",
                AcademicSession.objects.filter(
                    school=self.get_school(),
                ),
            ),
            "school_class": (
                "school_class_id",
                SchoolClass.objects.filter(
                    school=self.get_school(),
                ),
            ),
            "staff": (
                "staff_id",
                StaffProfile.objects.filter(
                    school=self.get_school(),
                ),
            ),
        }

        if include_subject:
            filter_fields["subject"] = (
                "subject_id",
                Subject.objects.filter(
                    school=self.get_school(),
                ),
            )

        for parameter, (lookup, allowed_queryset) in filter_fields.items():
            value = self.request.query_params.get(parameter)

            if value is None:
                continue

            try:
                is_valid = allowed_queryset.filter(id=value).exists()
            except (DjangoValidationError, ValueError, TypeError):
                is_valid = False

            if not is_valid:
                raise ValidationError({
                    parameter: "Invalid selection for this school."
                })

            queryset = queryset.filter(**{lookup: value})

        return queryset


# ============================================================
# STAFF DEPARTMENTS
# ============================================================

class StaffDepartmentListCreateView(
    StaffSchoolQuerysetMixin,
    generics.ListCreateAPIView,
):
    """
    GET: List departments belonging to the requested school.
    POST: Create a department in the requested school.
    """

    permission_classes = [
        IsAuthenticated,
        HasStaffPermission,
    ]

    serializer_class = StaffDepartmentSerializer

    def get_queryset(self):
        self.get_membership()
        return self.get_department_queryset()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def perform_create(self, serializer):
        self.get_membership()
        serializer.save(school=self.get_school())

# ============================================================
# STAFF ROLE MANAGEMENT
# ============================================================

class StaffProfileRoleManagementView(
    StaffSchoolQuerysetMixin,
    APIView,
):
    """
    Add, change, or remove an existing staff member's school role.

    Only School Owners and School Admins can manage employee roles.
    School Admins cannot manage protected roles.
    Ownership transfers are handled separately.
    """

    permission_classes = [IsAuthenticated, IsActiveSchoolMember]

    TEACHING_ROLES = {
        SchoolMembership.Role.TEACHER,
        SchoolMembership.Role.PRINCIPAL,
        SchoolMembership.Role.HEADMASTER,
        SchoolMembership.Role.HEADMISTRESS,
        SchoolMembership.Role.HEAD_OF_SCHOOL,
        SchoolMembership.Role.VICE_PRINCIPAL,
    }

    NON_TEACHING_ROLES = {
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.HEADMASTER,
        SchoolMembership.Role.HEADMISTRESS,
        SchoolMembership.Role.HEAD_OF_SCHOOL,
        SchoolMembership.Role.PRINCIPAL,
        SchoolMembership.Role.VICE_PRINCIPAL,
        SchoolMembership.Role.IT_ADMINISTRATOR,
        SchoolMembership.Role.ACCOUNTANT,
        SchoolMembership.Role.STAFF,
    }

    PROTECTED_ROLES = {
        SchoolMembership.Role.SCHOOL_OWNER,
        SchoolMembership.Role.SCHOOL_ADMIN,
    }

    MANAGEABLE_STAFF_ROLES = (
        TEACHING_ROLES | NON_TEACHING_ROLES
    ) - PROTECTED_ROLES

    def post(self, request, school_id, staff_id):
        actor_membership = self.get_membership()

        if actor_membership.role not in {
            SchoolMembership.Role.SCHOOL_OWNER,
            SchoolMembership.Role.SCHOOL_ADMIN,
        }:
            raise PermissionDenied(
                "Only School Owners and School Admins can manage staff roles."
            )

        action = request.data.get("action")
        target_role = request.data.get("role")
        current_role = request.data.get("current_role")

        if not isinstance(action, str) or action not in {"add", "change", "remove"}:
            raise ValidationError({
                "action": "Choose 'add', 'change', or 'remove'."
            })

        valid_roles = {
            choice[0]
            for choice in SchoolMembership.Role.choices
        }

        if action in {"add", "change"}:
            if not isinstance(target_role, str) or not target_role:
                raise ValidationError({
                    "role": "A valid target role is required."
                })

            if target_role not in valid_roles:
                raise ValidationError({
                    "role": "Invalid school role."
                })

            if target_role == SchoolMembership.Role.SCHOOL_OWNER:
                raise ValidationError({
                    "role": (
                        "School Owner assignments require a separate "
                        "ownership transfer."
                    )
                })

            if (
                actor_membership.role == SchoolMembership.Role.SCHOOL_ADMIN
                and target_role in self.PROTECTED_ROLES
            ):
                raise PermissionDenied(
                    "School Admins cannot assign or manage protected roles."
                )

        if action in {"change", "remove"}:
            if not isinstance(current_role, str) or not current_role:
                raise ValidationError({
                    "current_role": "The existing role to change or remove is required."
                })

            if current_role not in valid_roles:
                raise ValidationError({
                    "current_role": "Invalid existing school role."
                })

            if current_role in self.PROTECTED_ROLES:
                raise PermissionDenied(
                    "Protected roles cannot be changed or removed through staff role management."
                )

        with transaction.atomic():
            profile = get_object_or_404(
                StaffProfile.objects.select_for_update().select_related(
                    "school",
                    "user",
                ),
                id=staff_id,
                school_id=school_id,
            )

            if not profile.user_id:
                raise ValidationError({
                    "staff": "This staff profile has no linked login account."
                })


            memberships = list(
                SchoolMembership.objects.select_for_update().filter(
                    school_id=school_id,
                    user_id=profile.user_id,
                )
            )

            if action in {"add", "change"}:
                existing_target = next(
                    (
                        membership
                        for membership in memberships
                        if membership.role == target_role
                    ),
                    None,
                )

                if existing_target:
                    if existing_target.status == SchoolMembership.Status.ACTIVE:
                        raise ValidationError({
                            "role": "This staff member already has that active role."
                        })

                    if not (
                        action == "add"
                        and existing_target.status == SchoolMembership.Status.REVOKED
                    ):
                        raise ValidationError({
                            "role": (
                                "A membership for this role already exists with "
                                f"status '{existing_target.status}'. "
                                "Resolve that membership first."
                            )
                        })

            if action == "add":
                if existing_target:
                    existing_target.status = SchoolMembership.Status.ACTIVE
                    existing_target.joined_at = timezone.now()
                    existing_target.save(
                        update_fields=["status", "joined_at", "updated_at"]
                    )
                else:
                    SchoolMembership.objects.create(
                        school_id=school_id,
                        user_id=profile.user_id,
                        role=target_role,
                        status=SchoolMembership.Status.ACTIVE,
                        joined_at=timezone.now(),
                    )

            else:
                source_membership = next(
                    (
                        membership
                        for membership in memberships
                        if membership.role == current_role
                        and membership.status == SchoolMembership.Status.ACTIVE
                    ),
                    None,
                )

                if source_membership is None:
                    raise ValidationError({
                        "current_role": (
                            "The staff member does not have that active role."
                        )
                    })

                if action == "change":
                    source_membership.role = target_role
                    source_membership.save(
                        update_fields=["role", "updated_at"]
                    )

                else:
                    active_staff_roles = [
                        membership
                        for membership in memberships
                        if membership.status == SchoolMembership.Status.ACTIVE
                        and membership.role in self.MANAGEABLE_STAFF_ROLES
                        and membership.role not in self.PROTECTED_ROLES
                    ]

                    if len(active_staff_roles) <= 1:
                        raise ValidationError({
                            "current_role": (
                                "You cannot remove the staff member's last active staff role."
                            )
                        })

                    source_membership.status = SchoolMembership.Status.REVOKED
                    source_membership.save(
                        update_fields=["status", "updated_at"]
                    )

            return Response(
                {
                    "detail": (
                        "Staff role added successfully."
                        if action == "add"
                        else (
                            "Staff role changed successfully."
                            if action == "change"
                            else "Staff role removed successfully."
                        )
                    ),
                    "action": action,
                    "role": target_role if action != "remove" else current_role,
                },
                status=(
                    status.HTTP_201_CREATED
                    if action == "add"
                    else status.HTTP_200_OK
                ),
            )


class StaffDepartmentDetailView(
    StaffSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    """
    GET: Retrieve a department.
    PUT/PATCH: Update a department.

    DELETE is intentionally not implemented.
    """

    permission_classes = [
        IsAuthenticated,
        HasStaffPermission,
    ]

    serializer_class = StaffDepartmentSerializer
    lookup_field = "id"
    lookup_url_kwarg = "department_id"

    def get_queryset(self):
        self.get_membership()
        return self.get_department_queryset()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context


# ============================================================
# STAFF PROFILES
# ============================================================

class StaffProfileListCreateView(
    StaffSchoolQuerysetMixin,
    generics.ListAPIView,
):
    """
    GET: List staff profiles belonging to the requested school.

    Staff profiles are created through approved onboarding workflows.
    """

    permission_classes = [
        IsAuthenticated,
        HasStaffDirectoryPermission,
    ]

    serializer_class = StaffProfileSerializer

    def get_queryset(self):
        self.get_membership()
        return self.get_staff_profile_queryset().filter(
            status=StaffProfile.Status.ACTIVE
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

class FormerStaffListView(
    StaffSchoolQuerysetMixin,
    generics.ListAPIView,
):
    """
    List staff members removed from the school's active directory.

    Only the School Owner and IT Administrator can access this view.
    """

    permission_classes = [
        IsAuthenticated,
        IsSchoolOwnerOrITAdministrator,
    ]

    serializer_class = StaffProfileSerializer

    def get_queryset(self):
        self.get_membership()
        return self.get_staff_profile_queryset().filter(
            status=StaffProfile.Status.TERMINATED
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context


class StaffProfileRemovalView(
    StaffSchoolQuerysetMixin,
    APIView,
):
    """
    Soft-remove a staff member from the school's active records.

    Only the School Owner and IT Administrator can perform this action.
    The staff profile, historical records and original membership roles
    are preserved for possible restoration.
    """

    permission_classes = [
        IsAuthenticated,
        IsSchoolOwnerOrITAdministrator,
    ]

    def post(self, request, school_id, staff_id):
        school = self.get_school()

        with transaction.atomic():
            staff = get_object_or_404(
                StaffProfile.objects.select_for_update(),
                school=school,
                id=staff_id,
            )

            if staff.status == StaffProfile.Status.TERMINATED:
                raise ValidationError({
                    "detail": "This staff member is already terminated."
                })

            linked_user_id = staff.user_id
            active_memberships = []

            if linked_user_id:
                active_memberships = list(
                    SchoolMembership.objects.select_for_update().filter(
                        school=school,
                        user_id=linked_user_id,
                        status=SchoolMembership.Status.ACTIVE,
                    )
                )

                protected_roles = {
                    SchoolMembership.Role.SCHOOL_OWNER,
                    SchoolMembership.Role.SCHOOL_ADMIN,
                }

                if any(
                    membership.role in protected_roles
                    for membership in active_memberships
                ):
                    raise PermissionDenied(
                        "A School Owner or School Admin account "
                        "cannot be removed from the staff directory."
                    )

                if not active_memberships:
                    raise ValidationError({
                        "detail": (
                            "This staff member has no active school "
                            "memberships to preserve. Review the account "
                            "before attempting removal."
                        )
                    })

                # Preserve every active role before revoking access.
                staff.removed_membership_roles = [
                    membership.role
                    for membership in active_memberships
                ]

            staff.status = StaffProfile.Status.TERMINATED

            if staff.termination_date is None:
                staff.termination_date = timezone.localdate()

            # Save while the original memberships are still active.
            # StaffProfile.clean() requires a compatible active membership.
            staff.save()

            if active_memberships:
                SchoolMembership.objects.filter(
                    id__in=[
                        membership.id
                        for membership in active_memberships
                    ],
                    status=SchoolMembership.Status.ACTIVE,
                ).update(
                    status=SchoolMembership.Status.REVOKED
                )

        return Response({
            "detail": (
                f"{staff.full_name} has been removed from "
                "the school's active staff directory."
            ),
            "staff_id": str(staff.id),
            "status": StaffProfile.Status.TERMINATED,
            "termination_date": staff.termination_date,
        })



class StaffProfileRestoreView(
    StaffSchoolQuerysetMixin,
    APIView,
):
    """
    Restore a terminated staff member to the active staff directory.

    Reactivates the exact school memberships preserved during removal.
    Staff without linked login accounts can also be restored.
    """

    permission_classes = [
        IsAuthenticated,
        IsSchoolOwnerOrITAdministrator,
    ]

    def post(self, request, school_id, staff_id):
        school = self.get_school()

        with transaction.atomic():
            staff = get_object_or_404(
                StaffProfile.objects.select_for_update(),
                school=school,
                id=staff_id,
            )

            if staff.status != StaffProfile.Status.TERMINATED:
                raise ValidationError({
                    "detail": (
                        "Only terminated staff members can be restored."
                    )
                })

            saved_roles = staff.removed_membership_roles or []

            if staff.user_id:
                if not saved_roles:
                    raise ValidationError({
                        "detail": (
                            "No previously active membership roles were "
                            "preserved for this staff member. Contact "
                            "support before restoring this account."
                        )
                    })

                memberships = list(
                    SchoolMembership.objects.select_for_update().filter(
                        school=school,
                        user_id=staff.user_id,
                        role__in=saved_roles,
                    )
                )

                membership_by_role = {
                    membership.role: membership
                    for membership in memberships
                }

                # Validate all original memberships first.
                for role in saved_roles:
                    membership = membership_by_role.get(role)

                    if membership is None:
                        raise ValidationError({
                            "detail": (
                                f"The original '{role}' membership "
                                "could not be found. Contact support."
                            )
                        })

                    if membership.status not in (
                        SchoolMembership.Status.REVOKED,
                        SchoolMembership.Status.ACTIVE,
                    ):
                        raise ValidationError({
                            "detail": (
                                f"The '{role}' membership currently has "
                                f"status '{membership.status}'. Review it "
                                "before restoring this staff member."
                            )
                        })

                # Reactivate the original memberships.
                for role in saved_roles:
                    membership = membership_by_role[role]

                    if membership.status == SchoolMembership.Status.REVOKED:
                        membership.status = SchoolMembership.Status.ACTIVE
                        membership.joined_at = timezone.now()
                        membership.save(
                            update_fields=[
                                "status",
                                "joined_at",
                                "updated_at",
                            ]
                        )

            # Restore the original staff profile.
            staff.status = StaffProfile.Status.ACTIVE
            staff.termination_date = None
            staff.removed_membership_roles = []
            staff.save()

        return Response({
            "detail": (
                f"{staff.full_name} has been successfully restored "
                "to the active staff directory."
            ),
            "staff_id": str(staff.id),
            "status": StaffProfile.Status.ACTIVE,
        })



class StaffProfileDetailView(
    StaffSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    """
    GET: Retrieve a staff profile.
    PUT/PATCH: Update a staff profile.

    DELETE is intentionally not implemented.
    """

    permission_classes = [
        IsAuthenticated,
        HasStaffDirectoryPermission,
    ]

    serializer_class = StaffProfileSerializer
    lookup_field = "id"
    lookup_url_kwarg = "staff_id"

    def get_queryset(self):
        self.get_membership()
        return self.get_staff_profile_queryset()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

# ============================================================
# CLASS TEACHER ASSIGNMENTS
# ============================================================

class ClassTeacherAssignmentListCreateView(
    StaffSchoolQuerysetMixin,
    generics.ListCreateAPIView,
):
    """
    GET: List class teacher assignments.
    POST: Assign a teacher to a class for an academic session.
    """

    permission_classes = [
        IsAuthenticated,
        HasStaffPermission,
    ]

    serializer_class = ClassTeacherAssignmentSerializer

    def get_queryset(self):
        self.get_membership()

        queryset = self.get_class_teacher_assignment_queryset()

        return self.apply_assignment_filters(queryset)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def perform_create(self, serializer):
        serializer.save(school=self.get_school())


class ClassTeacherAssignmentDetailView(
    StaffSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    """
    GET: Retrieve a class teacher assignment.
    PUT/PATCH: Update an assignment.

    DELETE is intentionally not implemented.
    """

    permission_classes = [
        IsAuthenticated,
        HasStaffPermission,
    ]

    serializer_class = ClassTeacherAssignmentSerializer
    lookup_field = "id"
    lookup_url_kwarg = "assignment_id"

    def get_queryset(self):
        self.get_membership()
        return self.get_class_teacher_assignment_queryset()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context


# ============================================================
# SUBJECT TEACHER ASSIGNMENTS
# ============================================================

class SubjectTeacherAssignmentListCreateView(
    StaffSchoolQuerysetMixin,
    generics.ListCreateAPIView,
):
    """
    GET: List subject teacher assignments.
    POST: Assign a teacher to a subject and class for a session.
    """

    permission_classes = [
        IsAuthenticated,
        HasStaffPermission,
    ]

    serializer_class = SubjectTeacherAssignmentSerializer

    def get_queryset(self):
        self.get_membership()

        queryset = self.get_subject_teacher_assignment_queryset()

        return self.apply_assignment_filters(
            queryset,
            include_subject=True,
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def perform_create(self, serializer):
        serializer.save(school=self.get_school())


class SubjectTeacherAssignmentDetailView(
    StaffSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    """
    GET: Retrieve a subject teacher assignment.
    PUT/PATCH: Update an assignment.

    DELETE is intentionally not implemented.
    """

    permission_classes = [
        IsAuthenticated,
        HasStaffPermission,
    ]

    serializer_class = SubjectTeacherAssignmentSerializer
    lookup_field = "id"
    lookup_url_kwarg = "assignment_id"

    def get_queryset(self):
        self.get_membership()
        return self.get_subject_teacher_assignment_queryset()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context
