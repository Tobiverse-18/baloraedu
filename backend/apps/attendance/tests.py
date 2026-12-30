
from datetime import date

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import (
    AcademicSession,
    ClassLevel,
    SchoolClass,
)
from apps.attendance.models import AttendanceRecord
from apps.school_calendar.models import SchoolCalendarEvent
from apps.schools.models import School, SchoolMembership
from apps.staff.models import (
    ClassTeacherAssignment,
    StaffProfile,
)
from apps.students.models import (
    Guardian,
    Student,
    StudentEnrollment,
    StudentGuardian,
)


User = get_user_model()


class AttendanceAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="TestPassword123!",
            first_name="School",
            last_name="Owner",
        )

        self.school = School.objects.create(
            name="Attendance Test School",
            status=School.Status.ACTIVE,
        )

        self.owner_membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.owner,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.session = AcademicSession.objects.create(
            school=self.school,
            name="2026/2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 7, 31),
            is_current=True,
        )

        self.class_level = ClassLevel.objects.create(
            school=self.school,
            name="JSS 1",
            category=ClassLevel.Category.JUNIOR_SECONDARY,
        )

        self.school_class = SchoolClass.objects.create(
            school=self.school,
            class_level=self.class_level,
            section_name="A",
            is_active=True,
        )

        self.student = Student.objects.create(
            school=self.school,
            admission_number="BAL001",
            first_name="John",
            last_name="Doe",
            status=Student.Status.ACTIVE,
        )

        self.enrollment = StudentEnrollment.objects.create(
            school=self.school,
            student=self.student,
            session=self.session,
            school_class=self.school_class,
            enrollment_date=date(2026, 9, 1),
            status=StudentEnrollment.Status.ACTIVE,
        )

        # Tuesday: a normal instructional day.
        self.attendance_date = date(2026, 11, 10)

        # Saturday and Sunday for calendar restriction tests.
        self.saturday = date(2026, 11, 14)
        self.sunday = date(2026, 11, 15)

        self.roster_url = (
            f"/api/schools/{self.school.id}/attendance/roster/"
        )

        self.mark_url = (
            f"/api/schools/{self.school.id}/attendance/mark/"
        )

        self.client.force_authenticate(user=self.owner)

    def create_calendar_event(
        self,
        event_type,
        start_date,
        end_date=None,
        attendance_rule=None,
        title="Test Calendar Event",
    ):
        if end_date is None:
            end_date = start_date

        if attendance_rule is None:
            if event_type in SchoolCalendarEvent.CLOSED_EVENT_TYPES:
                attendance_rule = (
                    SchoolCalendarEvent.AttendanceRule.CLOSED
                )
            else:
                attendance_rule = (
                    SchoolCalendarEvent.AttendanceRule.REQUIRED
                )

        return SchoolCalendarEvent.objects.create(
            school=self.school,
            title=title,
            event_type=event_type,
            start_date=start_date,
            end_date=end_date,
            attendance_rule=attendance_rule,
            is_active=True,
            created_by=self.owner,
            updated_by=self.owner,
        )

    def get_roster(self, user=None, attendance_date=None):
        if user:
            self.client.force_authenticate(user=user)

        attendance_date = attendance_date or self.attendance_date

        return self.client.get(
            self.roster_url,
            {
                "class_id": str(self.school_class.id),
                "session_id": str(self.session.id),
                "date": attendance_date.isoformat(),
            },
        )

    def get_mark_payload(
        self,
        enrollment=None,
        attendance_date=None,
    ):
        enrollment = enrollment or self.enrollment
        attendance_date = attendance_date or self.attendance_date

        return {
            "school_class_id": str(self.school_class.id),
            "session_id": str(self.session.id),
            "attendance_date": attendance_date.isoformat(),
            "records": [
                {
                    "enrollment_id": str(enrollment.id),
                    "status": AttendanceRecord.Status.PRESENT,
                    "remarks": "",
                }
            ],
        }

    # ---------------------------------------------------------
    # Existing attendance tests
    # ---------------------------------------------------------

    def test_owner_can_retrieve_attendance_roster(self):
        response = self.get_roster()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data["total_students"], 1)
        self.assertEqual(response.data["total_marked"], 0)

        record = response.data["records"][0]

        self.assertEqual(
            record["student_name"],
            "John Doe",
        )

        self.assertEqual(
            record["admission_number"],
            "BAL001",
        )

        self.assertFalse(record["is_marked"])

    def test_owner_can_mark_attendance(self):
        response = self.client.post(
            self.mark_url,
            self.get_mark_payload(),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data["total_saved"], 1)
        self.assertEqual(response.data["created"], 1)
        self.assertEqual(response.data["updated"], 0)

        record = AttendanceRecord.objects.get(
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
        )

        self.assertEqual(
            record.status,
            AttendanceRecord.Status.PRESENT,
        )

        self.assertEqual(record.marked_by, self.owner)

    def test_existing_attendance_is_updated(self):
        AttendanceRecord.objects.create(
            school=self.school,
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
            status=AttendanceRecord.Status.ABSENT,
            marked_by=self.owner,
        )

        payload = self.get_mark_payload()
        payload["records"][0]["status"] = (
            AttendanceRecord.Status.LATE
        )

        response = self.client.post(
            self.mark_url,
            payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data["created"], 0)
        self.assertEqual(response.data["updated"], 1)

        record = AttendanceRecord.objects.get(
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
        )

        self.assertEqual(
            record.status,
            AttendanceRecord.Status.LATE,
        )

        self.assertEqual(
            AttendanceRecord.objects.filter(
                enrollment=self.enrollment,
                attendance_date=self.attendance_date,
            ).count(),
            1,
        )

    def test_roster_shows_existing_attendance(self):
        AttendanceRecord.objects.create(
            school=self.school,
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
            status=AttendanceRecord.Status.PRESENT,
            marked_by=self.owner,
        )

        response = self.get_roster()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data["total_marked"], 1)

        record = response.data["records"][0]

        self.assertTrue(record["is_marked"])
        self.assertEqual(
            record["status"],
            AttendanceRecord.Status.PRESENT,
        )

    def test_attendance_date_outside_session_is_rejected(self):
        payload = self.get_mark_payload()
        payload["attendance_date"] = "2028-01-01"

        response = self.client.post(
            self.mark_url,
            payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            AttendanceRecord.objects.count(),
            0,
        )

    def test_enrollment_from_another_class_is_rejected(self):
        another_level = ClassLevel.objects.create(
            school=self.school,
            name="JSS 2",
            category=ClassLevel.Category.JUNIOR_SECONDARY,
        )

        another_class = SchoolClass.objects.create(
            school=self.school,
            class_level=another_level,
            section_name="A",
        )

        another_student = Student.objects.create(
            school=self.school,
            admission_number="BAL002",
            first_name="Jane",
            last_name="Smith",
        )

        another_enrollment = StudentEnrollment.objects.create(
            school=self.school,
            student=another_student,
            session=self.session,
            school_class=another_class,
            enrollment_date=date(2026, 9, 1),
        )

        payload = self.get_mark_payload(
            enrollment=another_enrollment,
        )

        response = self.client.post(
            self.mark_url,
            payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            AttendanceRecord.objects.count(),
            0,
        )

    def test_teacher_cannot_access_unassigned_class(self):
        teacher = User.objects.create_user(
            email="teacher@example.com",
            password="TestPassword123!",
            first_name="Test",
            last_name="Teacher",
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=teacher,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.ACTIVE,
        )

        StaffProfile.objects.create(
            school=self.school,
            staff_number="STAFF001",
            first_name="Test",
            last_name="Teacher",
            staff_type=StaffProfile.StaffType.TEACHING,
            job_title="Class Teacher",
            user=teacher,
        )

        response = self.get_roster(user=teacher)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_assigned_teacher_can_mark_attendance(self):
        teacher = User.objects.create_user(
            email="assignedteacher@example.com",
            password="TestPassword123!",
            first_name="Assigned",
            last_name="Teacher",
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=teacher,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.ACTIVE,
        )

        staff_profile = StaffProfile.objects.create(
            school=self.school,
            staff_number="STAFF002",
            first_name="Assigned",
            last_name="Teacher",
            staff_type=StaffProfile.StaffType.TEACHING,
            job_title="Class Teacher",
            user=teacher,
        )

        ClassTeacherAssignment.objects.create(
            school=self.school,
            staff=staff_profile,
            school_class=self.school_class,
            session=self.session,
        )

        self.client.force_authenticate(user=teacher)

        response = self.client.post(
            self.mark_url,
            self.get_mark_payload(),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        record = AttendanceRecord.objects.get(
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
        )

        self.assertEqual(record.marked_by, teacher)

    def test_parent_only_sees_linked_students(self):
        parent = User.objects.create_user(
            email="parent@example.com",
            password="TestPassword123!",
            first_name="Test",
            last_name="Parent",
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=parent,
            role=SchoolMembership.Role.PARENT,
            status=SchoolMembership.Status.ACTIVE,
        )

        guardian = Guardian.objects.create(
            school=self.school,
            first_name="Test",
            last_name="Parent",
            phone_number="08012345678",
            user=parent,
            is_active=True,
        )

        StudentGuardian.objects.create(
            student=self.student,
            guardian=guardian,
            relationship=StudentGuardian.Relationship.FATHER,
            is_primary=True,
        )

        another_student = Student.objects.create(
            school=self.school,
            admission_number="BAL003",
            first_name="Other",
            last_name="Student",
        )

        StudentEnrollment.objects.create(
            school=self.school,
            student=another_student,
            session=self.session,
            school_class=self.school_class,
            enrollment_date=date(2026, 9, 1),
        )

        response = self.get_roster(user=parent)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data["total_students"], 1)

        self.assertEqual(
            response.data["records"][0]["student_id"],
            str(self.student.id),
        )

    def test_student_only_sees_own_attendance(self):
        student_user = User.objects.create_user(
            email="student@example.com",
            password="TestPassword123!",
            first_name="John",
            last_name="Doe",
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=student_user,
            role=SchoolMembership.Role.STUDENT,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.student.user = student_user
        self.student.save()

        another_student = Student.objects.create(
            school=self.school,
            admission_number="BAL004",
            first_name="Other",
            last_name="Student",
        )

        StudentEnrollment.objects.create(
            school=self.school,
            student=another_student,
            session=self.session,
            school_class=self.school_class,
            enrollment_date=date(2026, 9, 1),
        )

        response = self.get_roster(user=student_user)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data["total_students"], 1)

        self.assertEqual(
            response.data["records"][0]["student_id"],
            str(self.student.id),
        )

    # ---------------------------------------------------------
    # New calendar restriction tests
    # ---------------------------------------------------------

    def test_weekday_allows_attendance_by_default(self):
        response = self.get_roster(
            attendance_date=date(2026, 11, 10),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_saturday_attendance_roster_is_rejected(self):
        response = self.get_roster(
            attendance_date=self.saturday,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("Weekend", response.data["detail"])

    def test_sunday_attendance_roster_is_rejected(self):
        response = self.get_roster(
            attendance_date=self.sunday,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("Weekend", response.data["detail"])

    def test_saturday_attendance_submission_is_rejected(self):
        response = self.client.post(
            self.mark_url,
            self.get_mark_payload(
                attendance_date=self.saturday,
            ),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("Weekend", response.data["detail"])

        self.assertEqual(
            AttendanceRecord.objects.count(),
            0,
        )

    def test_sunday_attendance_submission_is_rejected(self):
        response = self.client.post(
            self.mark_url,
            self.get_mark_payload(
                attendance_date=self.sunday,
            ),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("Weekend", response.data["detail"])

        self.assertEqual(
            AttendanceRecord.objects.count(),
            0,
        )

    def test_public_holiday_blocks_attendance_roster(self):
        holiday_date = date(2026, 11, 11)

        self.create_calendar_event(
            event_type=SchoolCalendarEvent.EventType.PUBLIC_HOLIDAY,
            start_date=holiday_date,
            title="Public Holiday",
        )

        response = self.get_roster(
            attendance_date=holiday_date,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("Public Holiday", response.data["detail"])

    def test_public_holiday_blocks_attendance_submission(self):
        holiday_date = date(2026, 11, 11)

        self.create_calendar_event(
            event_type=SchoolCalendarEvent.EventType.PUBLIC_HOLIDAY,
            start_date=holiday_date,
            title="Public Holiday",
        )

        response = self.client.post(
            self.mark_url,
            self.get_mark_payload(
                attendance_date=holiday_date,
            ),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            AttendanceRecord.objects.count(),
            0,
        )

    def test_midterm_break_blocks_attendance(self):
        break_start = date(2026, 11, 11)
        break_end = date(2026, 11, 13)

        self.create_calendar_event(
            event_type=SchoolCalendarEvent.EventType.MIDTERM_BREAK,
            start_date=break_start,
            end_date=break_end,
            title="First Midterm Break",
        )

        for target_date in (
            date(2026, 11, 11),
            date(2026, 11, 12),
            date(2026, 11, 13),
        ):
            response = self.get_roster(
                attendance_date=target_date,
            )

            self.assertEqual(
                response.status_code,
                status.HTTP_400_BAD_REQUEST,
            )

    def test_special_saturday_school_day_allows_attendance(self):
        self.create_calendar_event(
            event_type=SchoolCalendarEvent.EventType.SPECIAL_SCHOOL_DAY,
            start_date=self.saturday,
            title="Special Saturday Classes",
        )

        roster_response = self.get_roster(
            attendance_date=self.saturday,
        )

        self.assertEqual(
            roster_response.status_code,
            status.HTTP_200_OK,
        )

        mark_response = self.client.post(
            self.mark_url,
            self.get_mark_payload(
                attendance_date=self.saturday,
            ),
            format="json",
        )

        self.assertEqual(
            mark_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            AttendanceRecord.objects.filter(
                enrollment=self.enrollment,
                attendance_date=self.saturday,
            ).count(),
            1,
        )

    def test_special_sunday_school_day_allows_attendance(self):
        self.create_calendar_event(
            event_type=SchoolCalendarEvent.EventType.SPECIAL_SCHOOL_DAY,
            start_date=self.sunday,
            title="Special Sunday Classes",
        )

        response = self.get_roster(
            attendance_date=self.sunday,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_closed_event_takes_precedence_over_special_school_day(self):
        # The model normally prevents overlapping active events.
        # bulk_create is intentional here to test service precedence
        # against conflicting records already present in the database.

        SchoolCalendarEvent.objects.bulk_create([
            SchoolCalendarEvent(
                school=self.school,
                title="Special Saturday Classes",
                event_type=(
                    SchoolCalendarEvent.EventType.SPECIAL_SCHOOL_DAY
                ),
                start_date=self.saturday,
                end_date=self.saturday,
                attendance_rule=(
                    SchoolCalendarEvent.AttendanceRule.REQUIRED
                ),
                is_active=True,
                created_by=self.owner,
                updated_by=self.owner,
            ),
            SchoolCalendarEvent(
                school=self.school,
                title="Emergency School Closure",
                event_type=(
                    SchoolCalendarEvent.EventType.SCHOOL_CLOSURE
                ),
                start_date=self.saturday,
                end_date=self.saturday,
                attendance_rule=(
                    SchoolCalendarEvent.AttendanceRule.CLOSED
                ),
                is_active=True,
                created_by=self.owner,
                updated_by=self.owner,
            ),
        ])

        response = self.get_roster(
            attendance_date=self.saturday,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn(
            "Emergency School Closure",
            response.data["detail"],
        )

        self.assertEqual(
            AttendanceRecord.objects.count(),
            0,
        )

    def test_inactive_holiday_does_not_block_attendance(self):
        event = self.create_calendar_event(
            event_type=SchoolCalendarEvent.EventType.PUBLIC_HOLIDAY,
            start_date=self.attendance_date,
            title="Cancelled Holiday",
        )

        event.is_active = False
        event.save()

        response = self.get_roster(
            attendance_date=self.attendance_date,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_other_school_calendar_event_does_not_block_attendance(self):
        another_school = School.objects.create(
            name="Another Attendance School",
            status=School.Status.ACTIVE,
        )

        SchoolCalendarEvent.objects.create(
            school=another_school,
            title="Other School Holiday",
            event_type=(
                SchoolCalendarEvent.EventType.PUBLIC_HOLIDAY
            ),
            start_date=self.attendance_date,
            end_date=self.attendance_date,
            attendance_rule=(
                SchoolCalendarEvent.AttendanceRule.CLOSED
            ),
            is_active=True,
        )

        response = self.get_roster(
            attendance_date=self.attendance_date,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_rejected_attendance_does_not_modify_existing_record(self):
        existing_record = AttendanceRecord.objects.create(
            school=self.school,
            enrollment=self.enrollment,
            attendance_date=self.saturday,
            status=AttendanceRecord.Status.PRESENT,
            marked_by=self.owner,
        )

        response = self.client.post(
            self.mark_url,
            self.get_mark_payload(
                attendance_date=self.saturday,
            ),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        existing_record.refresh_from_db()

        self.assertEqual(
            existing_record.status,
            AttendanceRecord.Status.PRESENT,
        )

        self.assertEqual(
            AttendanceRecord.objects.filter(
                enrollment=self.enrollment,
                attendance_date=self.saturday,
            ).count(),
            1,
        )

    # ---------------------------------------------------------
    # Attendance history tests
    # ---------------------------------------------------------

    def get_history(
        self,
        start_date=date(2026, 11, 10),
        end_date=date(2026, 11, 10),
        student_id=None,
        status_filter=None,
        user=None,
    ):
        if user:
            self.client.force_authenticate(user=user)

        params = {
            "class_id": str(self.school_class.id),
            "session_id": str(self.session.id),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        }

        if student_id:
            params["student_id"] = str(student_id)

        if status_filter:
            params["status"] = status_filter

        return self.client.get(
            f"/api/schools/{self.school.id}/attendance/history/",
            params,
        )

    def test_history_includes_completed_historical_enrollments(self):
        self.enrollment.status = StudentEnrollment.Status.COMPLETED
        self.enrollment.save()

        self.student.status = Student.Status.GRADUATED
        self.student.save()

        AttendanceRecord.objects.create(
            school=self.school,
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
            status=AttendanceRecord.Status.PRESENT,
            marked_by=self.owner,
        )

        response = self.get_history()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["summary"]["total_students"],
            1,
        )

        self.assertEqual(
            response.data["summary"]["present"],
            1,
        )

        self.assertEqual(
            response.data["days"][0]["records"][0]["student_name"],
            "John Doe",
        )

    def test_unrecorded_attendance_is_not_counted_as_absent(self):
        response = self.get_history()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        summary = response.data["summary"]

        self.assertEqual(summary["expected_school_days"], 1)
        self.assertEqual(summary["expected_student_days"], 1)
        self.assertEqual(summary["unrecorded"], 1)
        self.assertEqual(summary["absent"], 0)
        self.assertEqual(summary["total_marked"], 0)

        self.assertEqual(
            AttendanceRecord.objects.count(),
            0,
        )

    def test_weekends_and_holidays_are_excluded_from_history(self):
        holiday = date(2026, 11, 11)

        self.create_calendar_event(
            event_type=SchoolCalendarEvent.EventType.PUBLIC_HOLIDAY,
            start_date=holiday,
            title="Public Holiday",
        )

        response = self.get_history(
            start_date=date(2026, 11, 10),
            end_date=date(2026, 11, 16),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["summary"]["expected_school_days"],
            4,
        )

        returned_dates = [
            item["date"]
            for item in response.data["days"]
        ]

        self.assertEqual(
            returned_dates,
            [
                "2026-11-10",
                "2026-11-12",
                "2026-11-13",
                "2026-11-16",
            ],
        )

    def test_individual_history_includes_unrecorded_days(self):
        AttendanceRecord.objects.create(
            school=self.school,
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
            status=AttendanceRecord.Status.PRESENT,
            marked_by=self.owner,
        )

        response = self.get_history(
            start_date=date(2026, 11, 10),
            end_date=date(2026, 11, 12),
            student_id=self.student.id,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        days = response.data["days"]

        self.assertEqual(len(days), 3)

        self.assertEqual(
            days[0]["records"][0]["status"],
            "present",
        )

        self.assertEqual(
            days[1]["records"][0]["status"],
            "unrecorded",
        )

        self.assertEqual(
            days[2]["records"][0]["status"],
            "unrecorded",
        )

    def test_attendance_rate_excludes_excused_and_unrecorded_days(self):
        dates_and_statuses = [
            (date(2026, 11, 10), AttendanceRecord.Status.PRESENT),
            (date(2026, 11, 11), AttendanceRecord.Status.ABSENT),
            (date(2026, 11, 12), AttendanceRecord.Status.LATE),
            (date(2026, 11, 13), AttendanceRecord.Status.EXCUSED),
        ]

        for attendance_date, attendance_status in dates_and_statuses:
            AttendanceRecord.objects.create(
                school=self.school,
                enrollment=self.enrollment,
                attendance_date=attendance_date,
                status=attendance_status,
                marked_by=self.owner,
            )

        response = self.get_history(
            start_date=date(2026, 11, 10),
            end_date=date(2026, 11, 16),
            student_id=self.student.id,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        summary = response.data["summary"]

        self.assertEqual(summary["expected_school_days"], 5)
        self.assertEqual(summary["present"], 1)
        self.assertEqual(summary["absent"], 1)
        self.assertEqual(summary["late"], 1)
        self.assertEqual(summary["excused"], 1)
        self.assertEqual(summary["unrecorded"], 1)

        self.assertEqual(
            summary["attendance_rate"],
            66.67,
        )

    def test_history_status_filter_returns_matching_records(self):
        AttendanceRecord.objects.create(
            school=self.school,
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
            status=AttendanceRecord.Status.PRESENT,
            marked_by=self.owner,
        )

        response = self.get_history(
            status_filter="present",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        records = response.data["days"][0]["records"]

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["status"], "present")

        # The summary still represents the complete date range.
        self.assertEqual(
            response.data["summary"]["present"],
            1,
        )

    def test_history_unrecorded_filter_returns_missing_records(self):
        response = self.get_history(
            status_filter="unrecorded",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        records = response.data["days"][0]["records"]

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["status"], "unrecorded")
        self.assertIsNone(records[0]["attendance_id"])

    def test_teacher_cannot_view_unassigned_class_history(self):
        teacher = User.objects.create_user(
            email="historyteacher@example.com",
            password="TestPassword123!",
            first_name="History",
            last_name="Teacher",
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=teacher,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.ACTIVE,
        )

        response = self.get_history(user=teacher)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_parent_only_sees_linked_child_history(self):
        parent = User.objects.create_user(
            email="historyparent@example.com",
            password="TestPassword123!",
            first_name="History",
            last_name="Parent",
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=parent,
            role=SchoolMembership.Role.PARENT,
            status=SchoolMembership.Status.ACTIVE,
        )

        guardian = Guardian.objects.create(
            school=self.school,
            first_name="History",
            last_name="Parent",
            phone_number="08012345678",
            user=parent,
            is_active=True,
        )

        StudentGuardian.objects.create(
            student=self.student,
            guardian=guardian,
            relationship=StudentGuardian.Relationship.FATHER,
            is_primary=True,
        )

        another_student = Student.objects.create(
            school=self.school,
            admission_number="BAL005",
            first_name="Another",
            last_name="Student",
        )

        another_enrollment = StudentEnrollment.objects.create(
            school=self.school,
            student=another_student,
            session=self.session,
            school_class=self.school_class,
            enrollment_date=date(2026, 9, 1),
        )

        AttendanceRecord.objects.create(
            school=self.school,
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
            status=AttendanceRecord.Status.PRESENT,
            marked_by=self.owner,
        )

        AttendanceRecord.objects.create(
            school=self.school,
            enrollment=another_enrollment,
            attendance_date=self.attendance_date,
            status=AttendanceRecord.Status.ABSENT,
            marked_by=self.owner,
        )

        response = self.get_history(user=parent)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["summary"]["total_students"],
            1,
        )

        records = response.data["days"][0]["records"]

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0]["student_id"],
            str(self.student.id),
        )

    def test_student_only_sees_own_history(self):
        student_user = User.objects.create_user(
            email="historystudent@example.com",
            password="TestPassword123!",
            first_name="John",
            last_name="Doe",
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=student_user,
            role=SchoolMembership.Role.STUDENT,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.student.user = student_user
        self.student.save()

        another_student = Student.objects.create(
            school=self.school,
            admission_number="BAL006",
            first_name="Another",
            last_name="Student",
        )

        another_enrollment = StudentEnrollment.objects.create(
            school=self.school,
            student=another_student,
            session=self.session,
            school_class=self.school_class,
            enrollment_date=date(2026, 9, 1),
        )

        AttendanceRecord.objects.create(
            school=self.school,
            enrollment=self.enrollment,
            attendance_date=self.attendance_date,
            status=AttendanceRecord.Status.PRESENT,
            marked_by=self.owner,
        )

        AttendanceRecord.objects.create(
            school=self.school,
            enrollment=another_enrollment,
            attendance_date=self.attendance_date,
            status=AttendanceRecord.Status.ABSENT,
            marked_by=self.owner,
        )

        response = self.get_history(user=student_user)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["summary"]["total_students"],
            1,
        )

        records = response.data["days"][0]["records"]

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0]["student_id"],
            str(self.student.id),
        )

    def test_history_rejects_another_schools_class(self):
        another_school = School.objects.create(
            name="Another History School",
            status=School.Status.ACTIVE,
        )

        another_level = ClassLevel.objects.create(
            school=another_school,
            name="JSS 1",
            category=ClassLevel.Category.JUNIOR_SECONDARY,
        )

        another_class = SchoolClass.objects.create(
            school=another_school,
            class_level=another_level,
            section_name="A",
        )

        response = self.client.get(
            f"/api/schools/{self.school.id}/attendance/history/",
            {
                "class_id": str(another_class.id),
                "session_id": str(self.session.id),
                "start_date": self.attendance_date.isoformat(),
                "end_date": self.attendance_date.isoformat(),
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_non_active_student_cannot_access_own_attendance_history(self):
        student_user = User.objects.create_user(
            email="inactive_history_student@example.com",
            password="TestPassword123!",
            first_name="John",
            last_name="Doe",
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=student_user,
            role=SchoolMembership.Role.STUDENT,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.student.user = student_user
        self.student.save()

        non_active_statuses = [
            Student.Status.INACTIVE,
            Student.Status.GRADUATED,
            Student.Status.TRANSFERRED,
            Student.Status.WITHDRAWN,
        ]

        for student_status in non_active_statuses:
            with self.subTest(student_status=student_status):
                self.student.status = student_status
                self.student.save(update_fields=["status"])

                response = self.get_history(user=student_user)

                self.assertEqual(
                    response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )