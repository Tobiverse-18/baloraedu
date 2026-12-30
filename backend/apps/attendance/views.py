
from datetime import timedelta
from apps.students.permissions import ensure_active_student_profile

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404

from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import AcademicSession, SchoolClass
from apps.attendance.models import AttendanceRecord
from apps.attendance.serializers import (
    AttendanceHistoryQuerySerializer,
    BulkAttendanceSerializer,
)
from apps.schools.models import School, SchoolMembership
from apps.schools.permissions import HasSchoolPermission
from apps.school_calendar.services import (
    get_school_day_status,
    get_school_day_statuses,
)
from apps.staff.models import ClassTeacherAssignment
from apps.students.models import (
    Guardian,
    Student,
    StudentEnrollment,
    StudentGuardian,
)


class AttendanceSchoolMixin:
    """
    Shared school and membership helpers for attendance endpoints.
    """

    def get_school(self):
        return get_object_or_404(
            School,
            id=self.kwargs["school_id"],
            status=School.Status.ACTIVE,
        )

    def get_membership(self, school):
        membership = getattr(
            self.request,
            "school_membership",
            None,
        )

        if (
            membership is None
            or membership.school_id != school.id
            or membership.user_id != self.request.user.id
            or membership.status != SchoolMembership.Status.ACTIVE
        ):
            raise PermissionDenied(
                "You do not have an active selected membership in this school."
            )

        return membership

    def ensure_instructional_day(self, school, attendance_date):
        """
        Prevent attendance access and submission on non-instructional days.
        """

        day_status = get_school_day_status(
            school=school,
            target_date=attendance_date,
        )

        if day_status["can_mark_attendance"]:
            return day_status

        event = day_status.get("event")

        if event:
            event = {
                **event,
                "start_date": event["start_date"].isoformat(),
                "end_date": event["end_date"].isoformat(),
            }

        raise ValidationError({
            "detail": day_status["reason"],
            "day_status": {
                **day_status,
                "date": attendance_date.isoformat(),
                "event": event,
            },
        })

    def check_teacher_class_access(
        self,
        membership,
        school,
        school_class,
        session,
    ):
        """
        Teachers can only access classes assigned to them
        for the selected academic session.
        """

        if membership.role != SchoolMembership.Role.TEACHER:
            return

        assignment_exists = ClassTeacherAssignment.objects.filter(
            school=school,
            school_class=school_class,
            session=session,
            staff__user=self.request.user,
            staff__school=school,
            staff__staff_type="teaching",
            staff__status="active",
        ).exists()

        if not assignment_exists:
            raise PermissionDenied(
                "You are not assigned as the class teacher "
                "for this class and academic session."
            )

    def get_accessible_enrollments(
        self,
        membership,
        school,
        school_class,
        session,
    ):
        """
        Returns active class enrollments visible to the member.

        Parents see only linked children.
        Students see only their own enrollment.
        Other permitted members see the complete class roster.
        """

        enrollments = StudentEnrollment.objects.filter(
            school=school,
            school_class=school_class,
            session=session,
            status=StudentEnrollment.Status.ACTIVE,
            student__status=Student.Status.ACTIVE,
        ).select_related(
            "student",
            "school_class",
            "session",
        )

        if membership.role == SchoolMembership.Role.PARENT:
            guardian_ids = Guardian.objects.filter(
                school=school,
                user=self.request.user,
                is_active=True,
            ).values_list("id", flat=True)

            linked_student_ids = StudentGuardian.objects.filter(
                guardian_id__in=guardian_ids,
                student__school=school,
            ).values_list("student_id", flat=True)

            enrollments = enrollments.filter(
                student_id__in=linked_student_ids,
            )

        elif membership.role == SchoolMembership.Role.STUDENT:
            enrollments = enrollments.filter(
                student__user=self.request.user,
            )

        return enrollments


class AttendanceRosterView(AttendanceSchoolMixin, APIView):
    """
    Retrieves the attendance roster for a class and date.
    """

    permission_classes = [
        IsAuthenticated,
        HasSchoolPermission,
    ]

    required_school_permission = "attendance.view"

    def get(self, request, school_id):
        school = self.get_school()
        membership = self.get_membership(school)

        query_serializer = serializers.Serializer(data={
            "class_id": request.query_params.get("class_id"),
            "session_id": request.query_params.get("session_id"),
            "date": request.query_params.get("date"),
        })

        query_serializer.fields["class_id"] = serializers.UUIDField()
        query_serializer.fields["session_id"] = serializers.UUIDField()
        query_serializer.fields["date"] = serializers.DateField()

        query_serializer.is_valid(raise_exception=True)

        query_data = query_serializer.validated_data

        school_class = get_object_or_404(
            SchoolClass,
            id=query_data["class_id"],
            school=school,
            is_active=True,
        )

        session = get_object_or_404(
            AcademicSession,
            id=query_data["session_id"],
            school=school,
        )

        attendance_date = query_data["date"]

        if not (
            session.start_date
            <= attendance_date
            <= session.end_date
        ):
            raise ValidationError({
                "date": (
                    "The selected date must fall within "
                    "the academic session."
                )
            })

        self.ensure_instructional_day(
            school=school,
            attendance_date=attendance_date,
        )

        self.check_teacher_class_access(
            membership=membership,
            school=school,
            school_class=school_class,
            session=session,
        )

        enrollments = self.get_accessible_enrollments(
            membership=membership,
            school=school,
            school_class=school_class,
            session=session,
        )

        enrollment_ids = [
            enrollment.id
            for enrollment in enrollments
        ]

        attendance_records = AttendanceRecord.objects.filter(
            school=school,
            enrollment_id__in=enrollment_ids,
            attendance_date=attendance_date,
        ).select_related("marked_by")

        attendance_map = {
            record.enrollment_id: record
            for record in attendance_records
        }

        roster = []

        for enrollment in enrollments:
            record = attendance_map.get(enrollment.id)
            student = enrollment.student

            roster.append({
                "student_id": str(student.id),
                "enrollment_id": str(enrollment.id),
                "admission_number": student.admission_number,
                "student_name": student.full_name,
                "class_name": school_class.full_name,
                "attendance_id": (
                    str(record.id) if record else None
                ),
                "attendance_date": attendance_date.isoformat(),
                "status": record.status if record else None,
                "remarks": record.remarks if record else "",
                "is_marked": record is not None,
            })

        return Response({
            "school_id": str(school.id),
            "school_class_id": str(school_class.id),
            "class_name": school_class.full_name,
            "session_id": str(session.id),
            "session_name": session.name,
            "attendance_date": attendance_date.isoformat(),
            "total_students": len(roster),
            "total_marked": sum(
                1 for item in roster if item["is_marked"]
            ),
            "records": roster,
        })


class AttendanceBulkMarkView(AttendanceSchoolMixin, APIView):
    """
    Creates or updates attendance records for multiple students.
    """

    permission_classes = [
        IsAuthenticated,
        HasSchoolPermission,
    ]

    required_school_permission = "attendance.manage"

    MANAGE_ROLES = {
        SchoolMembership.Role.SCHOOL_OWNER,
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.HEADMASTER,
        SchoolMembership.Role.HEADMISTRESS,
        SchoolMembership.Role.HEAD_OF_SCHOOL,
        SchoolMembership.Role.PRINCIPAL,
        SchoolMembership.Role.VICE_PRINCIPAL,
        SchoolMembership.Role.IT_ADMINISTRATOR,
        SchoolMembership.Role.TEACHER,
    }

    def post(self, request, school_id):
        school = self.get_school()
        membership = self.get_membership(school)

        if membership.role not in self.MANAGE_ROLES:
            raise PermissionDenied(
                "Your school role is not allowed to mark attendance."
            )

        serializer = BulkAttendanceSerializer(
            data=request.data,
            context={"school": school},
        )

        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        self.ensure_instructional_day(
            school=school,
            attendance_date=data["attendance_date"],
        )

        self.check_teacher_class_access(
            membership=membership,
            school=school,
            school_class=data["school_class"],
            session=data["session"],
        )

        enrollment_map = data["enrollment_map"]
        created_count = 0
        updated_count = 0

        try:
            with transaction.atomic():
                for item in data["records"]:
                    enrollment = enrollment_map[
                        item["enrollment_id"]
                    ]

                    record, created = (
                        AttendanceRecord.objects.update_or_create(
                            school=school,
                            enrollment=enrollment,
                            attendance_date=data["attendance_date"],
                            defaults={
                                "status": item["status"],
                                "remarks": item["remarks"],
                                "marked_by": request.user,
                            },
                        )
                    )

                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

        except IntegrityError:
            raise ValidationError({
                "detail": (
                    "Attendance could not be saved because of "
                    "a conflicting record. Please refresh and retry."
                )
            })

        return Response({
            "detail": "Attendance saved successfully.",
            "total_saved": created_count + updated_count,
            "created": created_count,
            "updated": updated_count,
            "attendance_date": (
                data["attendance_date"].isoformat()
            ),
        }, status=status.HTTP_200_OK)


class AttendanceHistoryView(AttendanceSchoolMixin, APIView):
    """
    Retrieves historical attendance records and daily summaries.

    Historical enrollments are included even when their current
    status is completed, promoted, transferred or withdrawn.

    Missing attendance records are reported as unrecorded.
    No database records are created for unrecorded days.
    """

    permission_classes = [
        IsAuthenticated,
        HasSchoolPermission,
    ]

    required_school_permission = "attendance.view"

    def get(self, request, school_id):
        school = self.get_school()
        membership = self.get_membership(school)

        if membership.role == SchoolMembership.Role.STUDENT:
            ensure_active_student_profile(
                user=request.user,
                school=school,
            )

        query_serializer = AttendanceHistoryQuerySerializer(
            data=request.query_params,
        )

        query_serializer.is_valid(raise_exception=True)
        filters = query_serializer.validated_data

        school_class = get_object_or_404(
            SchoolClass,
            id=filters["class_id"],
            school=school,
        )

        session = get_object_or_404(
            AcademicSession,
            id=filters["session_id"],
            school=school,
        )

        start_date = filters["start_date"]
        end_date = filters["end_date"]

        if (
            start_date < session.start_date
            or end_date > session.end_date
        ):
            raise ValidationError({
                "date_range": (
                    "The selected date range must fall entirely "
                    "within the academic session."
                )
            })

        self.check_teacher_class_access(
            membership=membership,
            school=school,
            school_class=school_class,
            session=session,
        )

        # Include historical enrollment statuses.
        # Do not filter by student.status or enrollment.status.
        enrollments = StudentEnrollment.objects.filter(
            school=school,
            school_class=school_class,
            session=session,
            enrollment_date__lte=end_date,
        ).select_related(
            "student",
            "school_class",
            "session",
        ).order_by(
            "student__last_name",
            "student__first_name",
        )

        # Parents can only see their linked children.
        if membership.role == SchoolMembership.Role.PARENT:
            guardian_ids = Guardian.objects.filter(
                school=school,
                user=request.user,
                is_active=True,
            ).values_list("id", flat=True)

            linked_student_ids = StudentGuardian.objects.filter(
                guardian_id__in=guardian_ids,
                student__school=school,
            ).values_list("student_id", flat=True)

            enrollments = enrollments.filter(
                student_id__in=linked_student_ids,
            )

        # Students can only see their own history.
        elif membership.role == SchoolMembership.Role.STUDENT:
            enrollments = enrollments.filter(
                student__user=request.user,
            )

        student_id = filters.get("student_id")

        if student_id:
            enrollments = enrollments.filter(
                student_id=student_id,
            )

        enrollment_list = list(enrollments)

        if student_id and not enrollment_list:
            raise ValidationError({
                "student_id": (
                    "No accessible enrollment was found for "
                    "this student in the selected class and session."
                )
            })

        enrollment_ids = [
            enrollment.id
            for enrollment in enrollment_list
        ]

        attendance_records = AttendanceRecord.objects.filter(
            school=school,
            enrollment_id__in=enrollment_ids,
            attendance_date__gte=start_date,
            attendance_date__lte=end_date,
        ).select_related(
            "marked_by",
            "enrollment",
            "enrollment__student",
        ).order_by(
            "attendance_date",
            "enrollment__student__last_name",
        )

        attendance_map = {
            (record.enrollment_id, record.attendance_date): record
            for record in attendance_records
        }

        day_statuses = get_school_day_statuses(
            school=school,
            start_date=start_date,
            end_date=end_date,
        )

        status_filter = filters.get("status")

        days = []

        overall = {
            "present": 0,
            "absent": 0,
            "late": 0,
            "excused": 0,
            "unrecorded": 0,
            "expected_student_days": 0,
            "marked": 0,
        }

        expected_days = 0
        current_date = start_date

        while current_date <= end_date:
            day_status = day_statuses[current_date]

            # Closed days and weekends are excluded.
            if not day_status["is_instructional_day"]:
                current_date += timedelta(days=1)
                continue

            expected_days += 1

            eligible_enrollments = [
                enrollment
                for enrollment in enrollment_list
                if enrollment.enrollment_date <= current_date
            ]

            daily_counts = {
                "present": 0,
                "absent": 0,
                "late": 0,
                "excused": 0,
                "unrecorded": 0,
            }

            daily_records = []

            for enrollment in eligible_enrollments:
                record = attendance_map.get(
                    (enrollment.id, current_date)
                )

                if record:
                    record_status = record.status
                    daily_counts[record_status] += 1

                    overall[record_status] += 1
                    overall["marked"] += 1

                    include_record = (
                        status_filter is None
                        or status_filter == record_status
                    )

                    if include_record:
                        daily_records.append({
                            "attendance_id": str(record.id),
                            "student_id": str(
                                enrollment.student_id
                            ),
                            "enrollment_id": str(enrollment.id),
                            "admission_number": (
                                enrollment.student.admission_number
                            ),
                            "student_name": (
                                enrollment.student.full_name
                            ),
                            "status": record_status,
                            "remarks": record.remarks,
                            "marked_by": (
                                record.marked_by.full_name
                                if record.marked_by
                                else None
                            ),
                            "created_at": record.created_at,
                            "updated_at": record.updated_at,
                        })

                else:
                    daily_counts["unrecorded"] += 1
                    overall["unrecorded"] += 1

                    if (
                        status_filter == "unrecorded"
                        or (
                            status_filter is None
                            and (
                                student_id
                                or membership.role == SchoolMembership.Role.STUDENT
                            )
                        )
                    ):
                        daily_records.append({
                            "attendance_id": None,
                            "student_id": str(
                                enrollment.student_id
                            ),
                            "enrollment_id": str(enrollment.id),
                            "admission_number": (
                                enrollment.student.admission_number
                            ),
                            "student_name": (
                                enrollment.student.full_name
                            ),
                            "status": "unrecorded",
                            "remarks": "",
                            "marked_by": None,
                            "created_at": None,
                            "updated_at": None,
                        })

            daily_total = len(eligible_enrollments)

            overall["expected_student_days"] += daily_total

            days.append({
                "date": current_date.isoformat(),
                "weekday": day_status["weekday"],
                "event": day_status["event"],
                "total_students": daily_total,
                "total_marked": (
                    daily_total - daily_counts["unrecorded"]
                ),
                "counts": daily_counts,
                "records": daily_records,
            })

            current_date += timedelta(days=1)

        expected_student_days = overall["expected_student_days"]

        # Attendance rate excludes excused and unrecorded days.
        attendance_rate_denominator = (
            overall["present"]
            + overall["absent"]
            + overall["late"]
        )

        attendance_rate = None

        if attendance_rate_denominator > 0:
            attendance_rate = round(
                (
                    (
                        overall["present"]
                        + overall["late"]
                    )
                    / attendance_rate_denominator
                ) * 100,
                2,
            )

        return Response({
            "school_id": str(school.id),
            "class_id": str(school_class.id),
            "class_name": school_class.full_name,
            "session_id": str(session.id),
            "session_name": session.name,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "student_id": (
                str(student_id) if student_id else None
            ),
            "filters": {
                "status": status_filter,
            },
            "summary": {
                "total_students": len(enrollment_list),
                "expected_school_days": expected_days,
                "expected_student_days": expected_student_days,
                "total_marked": overall["marked"],
                "present": overall["present"],
                "absent": overall["absent"],
                "late": overall["late"],
                "excused": overall["excused"],
                "unrecorded": overall["unrecorded"],
                "attendance_rate": attendance_rate,
            },
            "days": days,
        })
