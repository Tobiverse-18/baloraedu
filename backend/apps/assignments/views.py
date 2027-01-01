from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import AcademicSession
from apps.assignments.models import Assignment
from apps.assignments.serializers import AssignmentSerializer
from apps.schools.models import School, SchoolMembership
from apps.schools.permissions import (
    HasSchoolPermission,
    IsActiveSchoolMember,
)
from apps.schools.permission_registry import SchoolPermissions
from apps.students.models import Student, StudentEnrollment
from apps.students.permissions import ensure_active_student_profile


class AssignmentSchoolMixin:
    """
    Provides access to the active school in the request URL.
    """

    def get_school(self):
        if not hasattr(self, "_school"):
            self._school = get_object_or_404(
                School,
                id=self.kwargs["school_id"],
                status=School.Status.ACTIVE,
            )

        return self._school

class HasAssignmentStaffPermission(HasSchoolPermission):
    """
    Allows school staff with the required assignment permission.
    Students and parents cannot access staff assignment endpoints.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        membership = getattr(
            request,
            "school_membership",
            None,
        )

        return (
            membership is not None
            and membership.role not in (
                SchoolMembership.Role.STUDENT,
                SchoolMembership.Role.PARENT,
            )
        )


class AssignmentListCreateView(
    AssignmentSchoolMixin,
    generics.ListCreateAPIView,
):
    """
    Allows authorised school staff to view and create assignments.
    """

    serializer_class = AssignmentSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            self.required_school_permission = (
                SchoolPermissions.ASSIGNMENTS_MANAGE
            )
        else:
            self.required_school_permission = (
                SchoolPermissions.ASSIGNMENTS_VIEW
            )

        return [
            IsAuthenticated(),
            HasAssignmentStaffPermission(),
        ]

    def get_queryset(self):
        return (
            Assignment.objects.filter(
                school=self.get_school(),
            )
            .select_related(
                "class_level",
                "created_by",
            )
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def perform_create(self, serializer):
        membership = getattr(
            self.request,
            "school_membership",
            None,
        )

        if (
            membership is None
            or membership.school_id != self.get_school().id
        ):
            raise PermissionDenied(
                "You do not have an active membership in this school."
            )

        serializer.save(
            school=self.get_school(),
            created_by=self.request.user,
        )


class MyAssignmentsView(
    AssignmentSchoolMixin,
    APIView,
):
    """
    Returns assignments for the student's current class level.

    All sections belonging to that class level receive the same
    assignments.
    """

    permission_classes = [
        IsAuthenticated,
        IsActiveSchoolMember,
    ]

    def get(self, request, *args, **kwargs):
        school = self.get_school()

        membership = getattr(
            request,
            "school_membership",
            None,
        )

        if (
            membership is None
            or membership.role != SchoolMembership.Role.STUDENT
        ):
            raise PermissionDenied(
                "This endpoint is only available to student accounts."
            )

        ensure_active_student_profile(
            user=request.user,
            school=school,
        )

        student = get_object_or_404(
            Student,
            school=school,
            user=request.user,
            status=Student.Status.ACTIVE,
        )

        current_session = AcademicSession.objects.filter(
            school=school,
            is_current=True,
        ).first()

        if current_session is None:
            return Response([])

        current_enrollment = (
            StudentEnrollment.objects.filter(
                school=school,
                student=student,
                session=current_session,
                status=StudentEnrollment.Status.ACTIVE,
                school_class__is_active=True,
                school_class__class_level__is_active=True,
            )
            .select_related(
                "school_class",
                "school_class__class_level",
            )
            .first()
        )

        if current_enrollment is None:
            return Response([])

        class_level = current_enrollment.school_class.class_level

        assignments = (
            Assignment.objects.filter(
                school=school,
                class_level=class_level,
            )
            .select_related(
                "class_level",
                "created_by",
            )
        )

        serializer = AssignmentSerializer(
            assignments,
            many=True,
            context={
                "request": request,
                "school": school,
            },
        )

        return Response(serializer.data)