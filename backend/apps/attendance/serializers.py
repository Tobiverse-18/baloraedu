from rest_framework import serializers

from apps.academics.models import AcademicSession, SchoolClass
from apps.students.models import StudentEnrollment

from apps.attendance.models import AttendanceRecord


class AttendanceRosterSerializer(serializers.ModelSerializer):
    student_id = serializers.UUIDField(
        source="enrollment.student.id",
        read_only=True,
    )

    enrollment_id = serializers.UUIDField(
        source="enrollment.id",
        read_only=True,
    )

    admission_number = serializers.CharField(
        source="enrollment.student.admission_number",
        read_only=True,
    )

    student_name = serializers.CharField(
        source="enrollment.student.full_name",
        read_only=True,
    )

    class_name = serializers.CharField(
        source="enrollment.school_class.full_name",
        read_only=True,
    )

    class Meta:
        model = AttendanceRecord
        fields = [
            "id",
            "student_id",
            "enrollment_id",
            "admission_number",
            "student_name",
            "class_name",
            "attendance_date",
            "status",
            "remarks",
            "marked_by",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields


class BulkAttendanceItemSerializer(serializers.Serializer):
    enrollment_id = serializers.UUIDField()

    status = serializers.ChoiceField(
        choices=AttendanceRecord.Status.choices,
    )

    remarks = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=10000,
    )


class BulkAttendanceSerializer(serializers.Serializer):
    school_class_id = serializers.UUIDField()

    session_id = serializers.UUIDField()

    attendance_date = serializers.DateField()

    records = BulkAttendanceItemSerializer(
        many=True,
        allow_empty=False,
    )

    def validate(self, attrs):
        school = self.context.get("school")

        if school is None:
            raise serializers.ValidationError(
                "School context is required."
            )

        school_class = SchoolClass.objects.filter(
            id=attrs["school_class_id"],
            school=school,
            is_active=True,
        ).first()

        if school_class is None:
            raise serializers.ValidationError({
                "school_class_id": (
                    "The selected class does not exist "
                    "or is inactive in this school."
                )
            })

        session = AcademicSession.objects.filter(
            id=attrs["session_id"],
            school=school,
        ).first()

        if session is None:
            raise serializers.ValidationError({
                "session_id": (
                    "The selected academic session does not "
                    "belong to this school."
                )
            })

        attendance_date = attrs["attendance_date"]

        if not (
            session.start_date
            <= attendance_date
            <= session.end_date
        ):
            raise serializers.ValidationError({
                "attendance_date": (
                    "Attendance date must fall within "
                    "the selected academic session."
                )
            })

        enrollment_ids = [
            item["enrollment_id"]
            for item in attrs["records"]
        ]

        if len(enrollment_ids) != len(set(enrollment_ids)):
            raise serializers.ValidationError({
                "records": (
                    "An enrollment cannot appear more than once "
                    "in the same attendance submission."
                )
            })

        enrollments = StudentEnrollment.objects.filter(
            id__in=enrollment_ids,
            school=school,
            school_class=school_class,
            session=session,
            status=StudentEnrollment.Status.ACTIVE,
            student__status="active",
        )

        enrollment_map = {
            enrollment.id: enrollment
            for enrollment in enrollments
        }

        missing_ids = [
            str(enrollment_id)
            for enrollment_id in enrollment_ids
            if enrollment_id not in enrollment_map
        ]

        if missing_ids:
            raise serializers.ValidationError({
                "records": (
                    "One or more students are not actively enrolled "
                    "in the selected class and academic session."
                )
            })

        for enrollment in enrollment_map.values():
            if attendance_date < enrollment.enrollment_date:
                raise serializers.ValidationError({
                    "attendance_date": (
                        f"Attendance cannot be recorded before "
                        f"{enrollment.student.full_name}'s "
                        "enrollment date."
                    )
                })

        attrs["school_class"] = school_class
        attrs["session"] = session
        attrs["enrollment_map"] = enrollment_map

        return attrs

class AttendanceHistoryQuerySerializer(serializers.Serializer):
    class_id = serializers.UUIDField()
    session_id = serializers.UUIDField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()

    student_id = serializers.UUIDField(required=False)

    status = serializers.ChoiceField(
        choices=[
            ("present", "Present"),
            ("absent", "Absent"),
            ("late", "Late"),
            ("excused", "Excused"),
            ("unrecorded", "Unrecorded"),
        ],
        required=False,
    )

    def validate(self, attrs):
        if attrs["start_date"] > attrs["end_date"]:
            raise serializers.ValidationError({
                "end_date": "End date cannot be before start date."
            })

        if (
            attrs["end_date"] - attrs["start_date"]
        ).days > 365:
            raise serializers.ValidationError({
                "end_date": (
                    "Attendance history can cover a maximum "
                    "of 366 calendar days per request."
                )
            })

        return attrs