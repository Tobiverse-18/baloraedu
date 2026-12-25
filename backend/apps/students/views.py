from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated

from apps.schools.models import School, SchoolMembership
from apps.students.models import Student, StudentEnrollment
from apps.students.permissions import HasStudentPermission
from apps.students.serializers import (
    StudentSerializer,
    StudentEnrollmentSerializer,
)


class StudentSchoolQuerysetMixin:
    """
    Provides school and membership access for student-related views.
    Ensures that queries remain within the active school.
    """

    def get_school(self):
        if not hasattr(self, "_school"):
            self._school = get_object_or_404(
                School,
                id=self.kwargs["school_id"],
                status=School.Status.ACTIVE,
            )

        return self._school

    def get_membership(self):
        if not hasattr(self, "_membership"):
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
                raise PermissionDenied(
                    "You do not have an active selected membership in this school."
                )

            self._membership = membership

        return self._membership

    def get_student_queryset(self):
        queryset = Student.objects.filter(
            school=self.get_school()
        )

        membership = self.get_membership()

        if membership.role == SchoolMembership.Role.STUDENT:
            queryset = queryset.filter(
                user=self.request.user
            )

        elif membership.role == SchoolMembership.Role.PARENT:
            queryset = queryset.filter(
                guardian_links__guardian__user=self.request.user,
                guardian_links__guardian__is_active=True,
            ).distinct()

        return queryset


class StudentListCreateView(
    StudentSchoolQuerysetMixin,
    generics.ListCreateAPIView,
):
    permission_classes = [
        IsAuthenticated,
        HasStudentPermission,
    ]

    serializer_class = StudentSerializer

    def get_queryset(self):
        return self.get_student_queryset()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def perform_create(self, serializer):
        serializer.save(
            school=self.get_school()
        )


class StudentDetailView(
    StudentSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    permission_classes = [
        IsAuthenticated,
        HasStudentPermission,
    ]

    serializer_class = StudentSerializer

    lookup_field = "id"
    lookup_url_kwarg = "student_id"

    def get_queryset(self):
        return self.get_student_queryset()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context


class StudentEnrollmentListCreateView(
    StudentSchoolQuerysetMixin,
    generics.ListCreateAPIView,
):
    permission_classes = [
        IsAuthenticated,
        HasStudentPermission,
    ]

    serializer_class = StudentEnrollmentSerializer

    def get_queryset(self):
        queryset = StudentEnrollment.objects.filter(
            school=self.get_school()
        ).select_related(
            "student",
            "session",
            "school_class",
            "school_class__class_level",
        )

        membership = self.get_membership()

        if membership.role == SchoolMembership.Role.STUDENT:
            queryset = queryset.filter(
                student__user=self.request.user
            )

        elif membership.role == SchoolMembership.Role.PARENT:
            queryset = queryset.filter(
                student__guardian_links__guardian__user=self.request.user,
                student__guardian_links__guardian__is_active=True,
            ).distinct()

        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def perform_create(self, serializer):
        try:
            serializer.save(
                school=self.get_school()
            )

        except DjangoValidationError as exc:
            detail = getattr(
                exc,
                "message_dict",
                None,
            )

            if detail is None:
                detail = exc.messages

            raise ValidationError(detail)

        except IntegrityError:
            raise ValidationError({
                "detail": (
                    "This enrollment conflicts with an existing record. "
                    "Please refresh and try again."
                )
            })


class StudentEnrollmentDetailView(
    StudentSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    permission_classes = [
        IsAuthenticated,
        HasStudentPermission,
    ]

    serializer_class = StudentEnrollmentSerializer

    lookup_field = "id"
    lookup_url_kwarg = "enrollment_id"

    def get_queryset(self):
        queryset = StudentEnrollment.objects.filter(
            school=self.get_school()
        ).select_related(
            "student",
            "session",
            "school_class",
            "school_class__class_level",
        )

        membership = self.get_membership()

        if membership.role == SchoolMembership.Role.STUDENT:
            queryset = queryset.filter(
                student__user=self.request.user
            )

        elif membership.role == SchoolMembership.Role.PARENT:
            queryset = queryset.filter(
                student__guardian_links__guardian__user=self.request.user,
                student__guardian_links__guardian__is_active=True,
            ).distinct()

        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def perform_update(self, serializer):
        try:
            serializer.save()

        except DjangoValidationError as exc:
            detail = getattr(
                exc,
                "message_dict",
                None,
            )

            if detail is None:
                detail = exc.messages

            raise ValidationError(detail)

        except IntegrityError:
            raise ValidationError({
                "detail": (
                    "This enrollment conflicts with an existing record. "
                    "Please refresh and try again."
                )
            })