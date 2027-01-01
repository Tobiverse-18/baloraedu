from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from django.db.models import Prefetch
from rest_framework.response import Response

from django.db import IntegrityError, transaction
from rest_framework.views import APIView
from apps.schools.permissions import (
    IsActiveSchoolMember,
    IsSchoolOwnerOrITAdministrator,
)

from apps.students.permissions import (
    HasStudentPermission,
    ensure_active_student_profile,
)

from rest_framework import generics
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from apps.schools.permissions import IsActiveSchoolMember

from apps.schools.models import School, SchoolMembership
from apps.students.models import Student, StudentEnrollment
from apps.students.permissions import HasStudentPermission
from apps.academics.models import AcademicSession
from apps.students.serializers import (
    StudentSerializer,
    StudentEnrollmentSerializer,
    StudentDashboardSerializer,
    ParentStudentSerializer,
    ParentStudentEnrollmentSerializer,
    StudentSelfProfileSerializer,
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

            if membership.role == SchoolMembership.Role.STUDENT:
                ensure_active_student_profile(
                    user=self.request.user,
                    school=school,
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

class StudentSelfProfileView(
    StudentSchoolQuerysetMixin,
    generics.GenericAPIView,
):
    """
    Allows a student to view and update only their own
    permitted personal profile information.
    """

    permission_classes = [
        IsAuthenticated,
        IsActiveSchoolMember,
    ]

    serializer_class = StudentSelfProfileSerializer

    def get_object(self):
        membership = self.get_membership()

        if membership.role != SchoolMembership.Role.STUDENT:
            raise PermissionDenied(
                "This profile endpoint is only available to students."
            )

        return get_object_or_404(
            Student,
            school=self.get_school(),
            user=self.request.user,
            status=Student.Status.ACTIVE,
        )

    def get(self, request, *args, **kwargs):
        student = self.get_object()
        serializer = self.get_serializer(student)
        return Response(serializer.data)

    def patch(self, request, *args, **kwargs):
        student = self.get_object()

        serializer = self.get_serializer(
            student,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)

        try:
            serializer.save()
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", None)

            if detail is None:
                detail = exc.messages

            raise ValidationError(detail)

        return Response(serializer.data)

class StudentListCreateView(
    StudentSchoolQuerysetMixin,
    generics.ListAPIView,
):
    permission_classes = [
        IsAuthenticated,
        HasStudentPermission,
    ]

    serializer_class = StudentSerializer

    def get_queryset(self):
        queryset = self.get_student_queryset().filter(
            status=Student.Status.ACTIVE
        )

        current_session = AcademicSession.objects.filter(
            school=self.get_school(),
            is_current=True,
        ).first()

        if current_session is None:
            return queryset

        current_enrollments = (
            StudentEnrollment.objects.filter(
                school=self.get_school(),
                session=current_session,
                status=StudentEnrollment.Status.ACTIVE,
            )
            .select_related(
                "school_class",
                "school_class__class_level",
            )
        )

        return queryset.prefetch_related(
            Prefetch(
                "enrollments",
                queryset=current_enrollments,
                to_attr="current_active_enrollments",
            )
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def get_serializer_class(self):
        membership = self.get_membership()

        if membership.role == SchoolMembership.Role.PARENT:
            return ParentStudentSerializer

        return StudentSerializer


class FormerStudentListView(
    StudentSchoolQuerysetMixin,
    generics.ListAPIView,
):
    """
    List students removed from the school's active directory.

    Only the School Owner and IT Administrator can access this view.
    """

    permission_classes = [
        IsAuthenticated,
        IsSchoolOwnerOrITAdministrator,
    ]

    serializer_class = StudentSerializer

    def get_queryset(self):
        return self.get_student_queryset().filter(
            status=Student.Status.INACTIVE
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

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
        queryset = self.get_student_queryset()

        membership = self.get_membership()

        if membership.role == SchoolMembership.Role.PARENT:
            queryset = queryset.filter(
                status=Student.Status.ACTIVE
            )

        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def get_serializer_class(self):
        membership = self.get_membership()

        if membership.role == SchoolMembership.Role.PARENT:
            return ParentStudentSerializer

        return StudentSerializer

class StudentRemovalView(
    StudentSchoolQuerysetMixin,
    APIView,
):
    """
    Soft-remove a student from the school's active records.

    Only the School Owner and IT Administrator can perform this action.
    The student profile and historical records are preserved.
    """

    permission_classes = [
        IsAuthenticated,
        IsSchoolOwnerOrITAdministrator,
    ]

    def post(self, request, school_id, student_id):
        school = self.get_school()

        with transaction.atomic():
            student = get_object_or_404(
                Student.objects.select_for_update(),
                school=school,
                id=student_id,
            )

            if student.status != Student.Status.ACTIVE:
                raise ValidationError({
                    "detail": "This student is already inactive."
                })

            linked_user_id = student.user_id

            # Save the profile before revoking its membership.
            student.status = Student.Status.INACTIVE
            student.save()

            if linked_user_id:
                SchoolMembership.objects.filter(
                    school=school,
                    user_id=linked_user_id,
                    status=SchoolMembership.Status.ACTIVE,
                ).update(
                    status=SchoolMembership.Status.REVOKED
                )

        return Response({
            "detail": (
                f"{student.full_name} has been removed from "
                "the school's active student directory."
            ),
            "student_id": str(student.id),
            "status": Student.Status.INACTIVE,
        })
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

    def get_serializer_class(self):
        membership = self.get_membership()

        if membership.role == SchoolMembership.Role.PARENT:
            return ParentStudentEnrollmentSerializer

        return StudentEnrollmentSerializer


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

    def get_serializer_class(self):
        membership = self.get_membership()

        if membership.role == SchoolMembership.Role.PARENT:
            return ParentStudentEnrollmentSerializer

        return StudentEnrollmentSerializer

class StudentSchoolBrandingView(
    StudentSchoolQuerysetMixin,
    generics.GenericAPIView,
):
    permission_classes = [
        IsAuthenticated,
        IsActiveSchoolMember,
    ]

    def get(self, request, *args, **kwargs):
        membership = self.get_membership()

        if membership.role != SchoolMembership.Role.STUDENT:
            raise PermissionDenied(
                "This endpoint is only available to student accounts."
            )

        school = self.get_school()

        return Response({
            "name": school.name,
            "logo": (
                request.build_absolute_uri(school.logo.url)
                if school.logo
                else None
            ),
        })

class StudentDashboardView(StudentSchoolQuerysetMixin, generics.GenericAPIView):
    permission_classes = [
        IsAuthenticated,
        IsActiveSchoolMember,
    ]
    serializer_class = StudentDashboardSerializer

    def get(self, request, *args, **kwargs):
        membership = self.get_membership()

        if membership.role != SchoolMembership.Role.STUDENT:
            raise PermissionDenied(
                "This dashboard is only available to student accounts."
            )

        student = get_object_or_404(
            Student.objects.filter(
                school=self.get_school(),
                user=request.user,
            ),
        )

        current_session = AcademicSession.objects.filter(
            school=self.get_school(),
            is_current=True,
        ).first()

        current_term = None
        current_enrollment = None

        if current_session:
            current_term = current_session.terms.filter(
                is_current=True,
            ).first()

            current_enrollment = (
                StudentEnrollment.objects.filter(
                    school=self.get_school(),
                    student=student,
                    session=current_session,
                    status=StudentEnrollment.Status.ACTIVE,
                )
                .select_related(
                    "session",
                    "school_class",
                    "school_class__class_level",
                )
                .first()
            )

        data = {
            "student": student,
            "current_session": current_session,
            "current_term": current_term,
            "current_enrollment": current_enrollment,
        }

        serializer = self.get_serializer(data)
        return Response(serializer.data)


class StudentRestoreView(
    StudentSchoolQuerysetMixin,
    APIView,
):
    """
    Restore a former student to the school's active directory.

    Reuses the existing student profile and school membership.
    Only the School Owner and IT Administrator can restore students.
    """

    permission_classes = [
        IsAuthenticated,
        IsSchoolOwnerOrITAdministrator,
    ]

    def post(self, request, school_id, student_id):
        school = self.get_school()

        with transaction.atomic():
            student = get_object_or_404(
                Student.objects.select_for_update(),
                school=school,
                id=student_id,
            )

            if student.status != Student.Status.INACTIVE:
                raise ValidationError({
                    "detail": "Only inactive students can be restored."
                })

            # Reactivate the existing school membership first.
            if student.user_id:
                membership = (
                    SchoolMembership.objects.select_for_update()
                    .filter(
                        school=school,
                        user_id=student.user_id,
                        role=SchoolMembership.Role.STUDENT,
                    )
                    .first()
                )

                if membership is None:
                    raise ValidationError({
                        "detail": (
                            "The student's existing school membership "
                            "could not be found. Contact support."
                        )
                    })

                if membership.status not in (
                    SchoolMembership.Status.REVOKED,
                    SchoolMembership.Status.ACTIVE,
                ):
                    raise ValidationError({
                        "detail": (
                            "The student's membership is not revoked. "
                            "Please review its current status first."
                        )
                    })

                membership.status = SchoolMembership.Status.ACTIVE
                membership.save(update_fields=[
                    "status",
                    "updated_at",
                ])

            # The membership is now active, so Student.clean() passes.
            student.status = Student.Status.ACTIVE
            student.save()

        return Response({
            "detail": (
                f"{student.full_name} has been successfully "
                "restored to the active student directory."
            ),
            "student_id": str(student.id),
            "status": Student.Status.ACTIVE,
        })