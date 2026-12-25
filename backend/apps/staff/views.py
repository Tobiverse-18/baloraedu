from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from apps.academics.models import AcademicSession, SchoolClass, Subject
from apps.schools.models import School, SchoolMembership

from apps.staff.models import (
    ClassTeacherAssignment,
    StaffDepartment,
    StaffProfile,
    SubjectTeacherAssignment,
)

from apps.staff.permissions import HasStaffPermission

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
        serializer.save(school=self.get_school())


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
    generics.ListCreateAPIView,
):
    """
    GET: List staff profiles belonging to the requested school.
    POST: Create a staff profile in the requested school.
    """

    permission_classes = [
        IsAuthenticated,
        HasStaffPermission,
    ]

    serializer_class = StaffProfileSerializer

    def get_queryset(self):
        self.get_membership()
        return self.get_staff_profile_queryset()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def perform_create(self, serializer):
        serializer.save(school=self.get_school())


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
        HasStaffPermission,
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
