
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404
from apps.students.permissions import ensure_active_student_profile

from apps.academics.models import AcademicSession
from apps.schools.models import School, SchoolMembership
from apps.schools.permissions import IsActiveSchoolMember
from apps.students.models import Student, StudentEnrollment

from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.schools.models import SchoolMembership
from apps.schools.permissions import HasSchoolPermission
from apps.schools.permission_registry import SchoolPermissions
from apps.students.models import StudentEnrollment

from .models import (
    Timetable,
    TimetableEntry,
    TimetablePeriod,
    Classroom,
)
from .serializers import (
    TimetableSerializer,
    TimetableEntrySerializer,
    TimetablePeriodSerializer,
    ClassroomSerializer,
)
from .services import (
    create_timetable,
    save_timetable_entry,
    delete_timetable_entry,
    publish_timetable,
    return_timetable_to_draft,
    create_timetable_period,
    update_timetable_period,
    create_classroom,
    update_classroom,
)


MANAGEMENT_ROLES = (
    SchoolMembership.Role.SCHOOL_OWNER,
    SchoolMembership.Role.SCHOOL_ADMIN,
    SchoolMembership.Role.HEADMASTER,
    SchoolMembership.Role.HEADMISTRESS,
    SchoolMembership.Role.HEAD_OF_SCHOOL,
    SchoolMembership.Role.PRINCIPAL,
    SchoolMembership.Role.VICE_PRINCIPAL,
    SchoolMembership.Role.IT_ADMINISTRATOR,
)

VIEW_ROLES = MANAGEMENT_ROLES + (
    SchoolMembership.Role.ACCOUNTANT,
    SchoolMembership.Role.TEACHER,
    SchoolMembership.Role.STAFF,
    SchoolMembership.Role.PARENT,
    SchoolMembership.Role.STUDENT,
)


def convert_validation_error(exc):
    detail = getattr(exc, "message_dict", None)

    if detail is None:
        detail = exc.messages

    raise serializers.ValidationError(detail)


def handle_integrity_error():
    raise serializers.ValidationError({
        "detail": (
            "This timetable change conflicts with an existing "
            "record. Please refresh and try again."
        )
    })


class HasTimetableViewAccess(BasePermission):
    message = "You do not have permission to view timetables."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        view.required_school_permission = (
            SchoolPermissions.TIMETABLES_VIEW
        )

        if not HasSchoolPermission().has_permission(request, view):
            return False

        membership = getattr(
            request,
            "school_membership",
            None,
        )

        return (
            membership is not None
            and membership.role in VIEW_ROLES
        )


class HasTimetableManagementAccess(BasePermission):
    message = "You do not have permission to manage timetables."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        view.required_school_permission = (
            SchoolPermissions.TIMETABLES_MANAGE
        )

        if not HasSchoolPermission().has_permission(request, view):
            return False

        membership = getattr(
            request,
            "school_membership",
            None,
        )

        return (
            membership is not None
            and membership.role in MANAGEMENT_ROLES
        )


class TimetableAPIView(APIView):

    def get_school_id(self):
        return self.kwargs["school_id"]

    def get_timetable(self):
        return get_object_or_404(
            Timetable.objects.select_related(
                "school",
                "school_class",
                "term",
                "term__session",
            ).prefetch_related(
                "entries",
                "entries__period",
                "entries__classroom",
            ),
            id=self.kwargs["timetable_id"],
            school_id=self.get_school_id(),
        )

    def get_timetable_queryset(self, request):
        queryset = Timetable.objects.filter(
            school_id=self.get_school_id(),
        ).select_related(
            "school_class",
            "term",
            "term__session",
        ).prefetch_related(
            "entries",
            "entries__period",
            "entries__classroom",
        )

        membership = getattr(
            request,
            "school_membership",
            None,
        )

        if (
            membership is None
            or membership.school_id != self.get_school_id()
            or membership.user_id != request.user.id
            or membership.status != SchoolMembership.Status.ACTIVE
        ):
            raise PermissionDenied(
                "You do not have an active selected membership in this school."
            )

        if membership.role in MANAGEMENT_ROLES:
            return queryset

        queryset = queryset.filter(
            status=Timetable.Status.PUBLISHED,
        )

        if membership.role in (
            SchoolMembership.Role.ACCOUNTANT,
            SchoolMembership.Role.TEACHER,
            SchoolMembership.Role.STAFF,
        ):
            return queryset

        enrollments = StudentEnrollment.objects.filter(
            school_id=self.get_school_id(),
            session_id=OuterRef("term__session_id"),
            school_class_id=OuterRef("school_class_id"),
            status=StudentEnrollment.Status.ACTIVE,
        )

        if membership.role == SchoolMembership.Role.STUDENT:
            enrollments = enrollments.filter(
                student__user=request.user,
            )

        elif membership.role == SchoolMembership.Role.PARENT:
            enrollments = enrollments.filter(
                student__guardian_links__guardian__user=request.user,
                student__guardian_links__guardian__is_active=True,
            )

        else:
            return queryset.none()

        return queryset.annotate(
            has_accessible_enrollment=Exists(enrollments),
        ).filter(
            has_accessible_enrollment=True,
        )

class StudentTimetableView(APIView):
    permission_classes = [
        IsAuthenticated,
        IsActiveSchoolMember,
    ]

    def get(self, request, school_id):
        school = get_object_or_404(
            School,
            id=school_id,
            status=School.Status.ACTIVE,
        )

        membership = getattr(
            request,
            "school_membership",
            None,
        )

        if (
            membership is None
            or membership.school_id != school.id
            or membership.user_id != request.user.id
            or membership.status != SchoolMembership.Status.ACTIVE
        ):
            raise PermissionDenied(
                "You do not have an active selected membership in this school."
            )

        if membership.role != SchoolMembership.Role.STUDENT:
            raise PermissionDenied(
                "This timetable is only available to student accounts."
            )

        ensure_active_student_profile(
            user=request.user,
            school=school,
        )

        student = get_object_or_404(
            Student,
            school=school,
            user=request.user,
        )

        current_session = AcademicSession.objects.filter(
            school=school,
            is_current=True,
        ).first()

        if current_session is None:
            return Response({"timetable": None})

        current_term = current_session.terms.filter(
            is_current=True,
        ).first()

        if current_term is None:
            return Response({"timetable": None})

        enrollment = StudentEnrollment.objects.filter(
            school=school,
            student=student,
            session=current_session,
            status=StudentEnrollment.Status.ACTIVE,
        ).select_related(
            "school_class",
        ).first()

        if enrollment is None:
            return Response({"timetable": None})

        timetable = Timetable.objects.filter(
            school=school,
            school_class=enrollment.school_class,
            term=current_term,
            status=Timetable.Status.PUBLISHED,
        ).select_related(
            "school_class",
            "term",
            "term__session",
        ).prefetch_related(
            "entries",
            "entries__period",
            "entries__classroom",
        ).first()

        if timetable is None:
            return Response({"timetable": None})

        serializer = TimetableSerializer(
            timetable,
            context={
                "request": request,
                "view": self,
            },
        )

        return Response({
            "timetable": serializer.data,
        })

class TimetableListCreateView(TimetableAPIView):

    def get_permissions(self):
        if self.request.method == "POST":
            return [HasTimetableManagementAccess()]

        return [HasTimetableViewAccess()]

    def get(self, request, school_id):
        queryset = self.get_timetable_queryset(request)

        serializer = TimetableSerializer(
            queryset,
            many=True,
            context={
                "request": request,
                "view": self,
            },
        )

        return Response(serializer.data)

    def post(self, request, school_id):
        serializer = TimetableSerializer(
            data=request.data,
            context={
                "request": request,
                "view": self,
            },
        )

        serializer.is_valid(raise_exception=True)

        try:
            timetable = create_timetable(
                school_id=school_id,
                school_class=serializer.validated_data["school_class"],
                term=serializer.validated_data["term"],
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        output = TimetableSerializer(
            timetable,
            context={
                "request": request,
                "view": self,
            },
        )

        return Response(
            output.data,
            status=status.HTTP_201_CREATED,
        )


class TimetableDetailView(TimetableAPIView):
    permission_classes = [HasTimetableViewAccess]

    def get(self, request, school_id, timetable_id):
        timetable = get_object_or_404(
            self.get_timetable_queryset(request),
            id=timetable_id,
        )

        serializer = TimetableSerializer(
            timetable,
            context={
                "request": request,
                "view": self,
            },
        )

        return Response(serializer.data)


class TimetableEntryCreateView(TimetableAPIView):

    def get_permissions(self):
        return [HasTimetableManagementAccess()]

    def post(self, request, school_id, timetable_id):
        timetable = self.get_timetable()

        serializer = TimetableEntrySerializer(
            data=request.data,
            context={
                "request": request,
                "view": self,
                "timetable": timetable,
            },
        )

        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data

        try:
            entry = save_timetable_entry(
                school_id=school_id,
                timetable_id=timetable_id,
                subject_name=values["subject_name"],
                period_id=values["period"].pk,
                weekday=values["weekday"],
                classroom_id=(
                    values["classroom"].pk
                    if values.get("classroom")
                    else None
                ),
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        output = TimetableEntrySerializer(
            entry,
            context={
                "request": request,
                "view": self,
                "timetable": timetable,
            },
        )

        return Response(
            output.data,
            status=status.HTTP_201_CREATED,
        )


class TimetableEntryDetailView(TimetableAPIView):

    def get_permissions(self):
        if self.request.method == "GET":
            return [HasTimetableViewAccess()]

        return [HasTimetableManagementAccess()]

    def get_entry(self):
        timetable = self.get_timetable()

        entry = get_object_or_404(
            TimetableEntry.objects.select_related(
                "period",
                "classroom",
            ),
            id=self.kwargs["entry_id"],
            timetable=timetable,
        )

        return timetable, entry

    def get(self, request, school_id, timetable_id, entry_id):
        timetable, entry = self.get_entry()

        # Apply the same timetable visibility rules as the detail endpoint.
        visible = self.get_timetable_queryset(request).filter(
            id=timetable.pk,
        ).exists()

        if not visible:
            raise NotFound("Timetable not found.")

        serializer = TimetableEntrySerializer(
            entry,
            context={
                "request": request,
                "view": self,
                "timetable": timetable,
            },
        )

        return Response(serializer.data)

    def patch(self, request, school_id, timetable_id, entry_id):
        timetable, entry = self.get_entry()

        serializer = TimetableEntrySerializer(
            entry,
            data=request.data,
            partial=True,
            context={
                "request": request,
                "view": self,
                "timetable": timetable,
            },
        )

        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data

        subject_name = values.get(
            "subject_name",
            entry.subject_name,
        )

        period = values.get(
            "period",
            entry.period,
        )

        classroom = values.get(
            "classroom",
            entry.classroom,
        )

        weekday = values.get(
            "weekday",
            entry.weekday,
        )

        try:
            updated_entry = save_timetable_entry(
                school_id=school_id,
                timetable_id=timetable_id,
                entry_id=entry_id,
                subject_name=subject_name,
                period_id=period.pk,
                weekday=weekday,
                classroom_id=classroom.pk if classroom else None,
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        output = TimetableEntrySerializer(
            updated_entry,
            context={
                "request": request,
                "view": self,
                "timetable": timetable,
            },
        )

        return Response(output.data)

    def delete(self, request, school_id, timetable_id, entry_id):
        self.get_entry()

        try:
            delete_timetable_entry(
                school_id=school_id,
                timetable_id=timetable_id,
                entry_id=entry_id,
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        return Response(status=status.HTTP_204_NO_CONTENT)


class TimetablePublishView(TimetableAPIView):
    permission_classes = [HasTimetableManagementAccess]

    def post(self, request, school_id, timetable_id):
        try:
            timetable = publish_timetable(
                school_id=school_id,
                timetable_id=timetable_id,
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        serializer = TimetableSerializer(
            timetable,
            context={
                "request": request,
                "view": self,
            },
        )

        return Response(serializer.data)


class TimetableReturnToDraftView(TimetableAPIView):
    permission_classes = [HasTimetableManagementAccess]

    def post(self, request, school_id, timetable_id):
        try:
            timetable = return_timetable_to_draft(
                school_id=school_id,
                timetable_id=timetable_id,
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        serializer = TimetableSerializer(
            timetable,
            context={
                "request": request,
                "view": self,
            },
        )

        return Response(serializer.data)



class TimetablePeriodListCreateView(APIView):

    def get_permissions(self):
        if self.request.method == "GET":
            return [HasTimetableViewAccess()]

        return [HasTimetableManagementAccess()]

    def get(self, request, school_id):
        periods = TimetablePeriod.objects.filter(
            school_id=school_id,
            is_active=True,
        ).order_by("order", "start_time")

        serializer = TimetablePeriodSerializer(
            periods,
            many=True,
            context={"request": request, "view": self},
        )

        return Response(serializer.data)

    def post(self, request, school_id):
        serializer = TimetablePeriodSerializer(
            data=request.data,
            context={"request": request, "view": self},
        )

        serializer.is_valid(raise_exception=True)

        try:
            period = create_timetable_period(
                school_id=school_id,
                data=serializer.validated_data,
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        output = TimetablePeriodSerializer(
            period,
            context={"request": request, "view": self},
        )

        return Response(
            output.data,
            status=status.HTTP_201_CREATED,
        )



class TimetablePeriodDetailView(APIView):
    permission_classes = [HasTimetableManagementAccess]

    def get_object(self, school_id, period_id):
        return get_object_or_404(
            TimetablePeriod,
            pk=period_id,
            school_id=school_id,
        )

    def get(self, request, school_id, period_id):
        period = self.get_object(school_id, period_id)

        serializer = TimetablePeriodSerializer(
            period,
            context={"request": request, "view": self},
        )

        return Response(serializer.data)

    def patch(self, request, school_id, period_id):
        period = self.get_object(school_id, period_id)

        serializer = TimetablePeriodSerializer(
            period,
            data=request.data,
            partial=True,
            context={"request": request, "view": self},
        )

        serializer.is_valid(raise_exception=True)

        try:
            updated_period = update_timetable_period(
                school_id=school_id,
                period_id=period_id,
                data=serializer.validated_data,
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        output = TimetablePeriodSerializer(
            updated_period,
            context={"request": request, "view": self},
        )

        return Response(output.data)


class ClassroomListCreateView(APIView):
    permission_classes = [HasTimetableManagementAccess]

    def get(self, request, school_id):
        classrooms = Classroom.objects.filter(
            school_id=school_id,
        ).order_by("name")

        serializer = ClassroomSerializer(
            classrooms,
            many=True,
            context={"request": request, "view": self},
        )

        return Response(serializer.data)

    def post(self, request, school_id):
        serializer = ClassroomSerializer(
            data=request.data,
            context={"request": request, "view": self},
        )

        serializer.is_valid(raise_exception=True)

        try:
            classroom = create_classroom(
                school_id=school_id,
                data=serializer.validated_data,
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        output = ClassroomSerializer(
            classroom,
            context={"request": request, "view": self},
        )

        return Response(
            output.data,
            status=status.HTTP_201_CREATED,
        )


class ClassroomDetailView(APIView):
    permission_classes = [HasTimetableManagementAccess]

    def get_object(self, school_id, classroom_id):
        return get_object_or_404(
            Classroom,
            pk=classroom_id,
            school_id=school_id,
        )

    def get(self, request, school_id, classroom_id):
        classroom = self.get_object(school_id, classroom_id)

        serializer = ClassroomSerializer(
            classroom,
            context={"request": request, "view": self},
        )

        return Response(serializer.data)

    def patch(self, request, school_id, classroom_id):
        classroom = self.get_object(school_id, classroom_id)

        serializer = ClassroomSerializer(
            classroom,
            data=request.data,
            partial=True,
            context={"request": request, "view": self},
        )

        serializer.is_valid(raise_exception=True)

        try:
            updated_classroom = update_classroom(
                school_id=school_id,
                classroom_id=classroom_id,
                data=serializer.validated_data,
            )
        except DjangoValidationError as exc:
            convert_validation_error(exc)
        except IntegrityError:
            handle_integrity_error()

        output = ClassroomSerializer(
            updated_classroom,
            context={"request": request, "view": self},
        )

        return Response(output.data)
