from apps.staff.models import StaffProfile
from datetime import date

from django.contrib.auth import get_user_model

from rest_framework import status
from rest_framework.test import APITestCase

from apps.schools.models import School, SchoolMembership
from apps.school_calendar.models import SchoolCalendarEvent


User = get_user_model()


class SchoolCalendarAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            email="calendarowner@example.com",
            password="TestPassword123!",
            first_name="School",
            last_name="Owner",
        )

        self.school = School.objects.create(
            name="Calendar Test School",
            status=School.Status.ACTIVE,
        )

        self.owner_membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.owner,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.calendar_url = (
            f"/api/schools/{self.school.id}/calendar/"
        )

        self.day_status_url = (
            f"/api/schools/{self.school.id}/calendar/day-status/"
        )

        self.client.force_authenticate(user=self.owner)

    def create_user_with_role(self, email, role):
        user = User.objects.create_user(
            email=email,
            password="TestPassword123!",
            first_name="Test",
            last_name="Member",
        )

        membership = SchoolMembership.objects.create(
            school=self.school,
            user=user,
            role=role,
            status=SchoolMembership.Status.ACTIVE,
        )

        employee_roles = [
            SchoolMembership.Role.PRINCIPAL,
            SchoolMembership.Role.ACCOUNTANT,
            SchoolMembership.Role.TEACHER,
            SchoolMembership.Role.STAFF,
        ]

        if role in employee_roles:
            staff_type = (
                StaffProfile.StaffType.TEACHING
                if role in [
                    SchoolMembership.Role.PRINCIPAL,
                    SchoolMembership.Role.TEACHER,
                ]
                else StaffProfile.StaffType.NON_TEACHING
            )

            StaffProfile.objects.create(
                school=self.school,
                user=user,
                staff_number=f"CALENDAR-{user.pk}",
                first_name="Test",
                last_name="Member",
                job_title=role,
                staff_type=staff_type,
                status=StaffProfile.Status.ACTIVE,
            )

        return user, membership

    def get_event_payload(self, **overrides):
        payload = {
            "title": "Midterm Examination",
            "description": "Midterm examination period.",
            "event_type": SchoolCalendarEvent.EventType.EXAM,
            "start_date": "2026-11-16",
            "end_date": "2026-11-18",
            "attendance_rule": (
                SchoolCalendarEvent.AttendanceRule.REQUIRED
            ),
            "is_active": True,
        }

        payload.update(overrides)
        return payload

    def create_event(self, **overrides):
        return SchoolCalendarEvent.objects.create(
            school=self.school,
            title=overrides.get("title", "Test Event"),
            description=overrides.get("description", ""),
            event_type=overrides.get(
                "event_type",
                SchoolCalendarEvent.EventType.OTHER,
            ),
            start_date=overrides.get(
                "start_date",
                date(2026, 11, 16),
            ),
            end_date=overrides.get(
                "end_date",
                date(2026, 11, 16),
            ),
            attendance_rule=overrides.get(
                "attendance_rule",
                SchoolCalendarEvent.AttendanceRule.REQUIRED,
            ),
            is_active=overrides.get("is_active", True),
            created_by=self.owner,
            updated_by=self.owner,
        )

    # --------------------------------------------------
    # EVENT CREATION
    # --------------------------------------------------

    def test_school_owner_can_create_calendar_event(self):
        response = self.client.post(
            self.calendar_url,
            self.get_event_payload(),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            SchoolCalendarEvent.objects.count(),
            1,
        )

        event = SchoolCalendarEvent.objects.first()

        self.assertEqual(event.school, self.school)
        self.assertEqual(event.created_by, self.owner)
        self.assertEqual(event.title, "Midterm Examination")

    def test_school_admin_can_create_calendar_event(self):
        admin, _ = self.create_user_with_role(
            "calendaradmin@example.com",
            SchoolMembership.Role.SCHOOL_ADMIN,
        )

        self.client.force_authenticate(user=admin)

        response = self.client.post(
            self.calendar_url,
            self.get_event_payload(),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

    def test_principal_can_create_calendar_event(self):
        principal, _ = self.create_user_with_role(
            "principal@example.com",
            SchoolMembership.Role.PRINCIPAL,
        )

        self.client.force_authenticate(user=principal)

        response = self.client.post(
            self.calendar_url,
            self.get_event_payload(),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

    # --------------------------------------------------
    # ROLE PERMISSIONS
    # --------------------------------------------------

    def test_teacher_can_view_calendar(self):
        teacher, _ = self.create_user_with_role(
            "calendarteacher@example.com",
            SchoolMembership.Role.TEACHER,
        )

        self.create_event()

        self.client.force_authenticate(user=teacher)

        response = self.client.get(self.calendar_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)

    def test_teacher_cannot_create_calendar_event(self):
        teacher, _ = self.create_user_with_role(
            "readonlyteacher@example.com",
            SchoolMembership.Role.TEACHER,
        )

        self.client.force_authenticate(user=teacher)

        response = self.client.post(
            self.calendar_url,
            self.get_event_payload(),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertEqual(
            SchoolCalendarEvent.objects.count(),
            0,
        )

    def test_staff_can_view_calendar(self):
        staff, _ = self.create_user_with_role(
            "calendarstaff@example.com",
            SchoolMembership.Role.STAFF,
        )

        self.create_event()

        self.client.force_authenticate(user=staff)

        response = self.client.get(self.calendar_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)

    def test_parent_cannot_delete_calendar_event(self):
        parent, _ = self.create_user_with_role(
            "calendarparent@example.com",
            SchoolMembership.Role.PARENT,
        )

        event = self.create_event()

        self.client.force_authenticate(user=parent)

        response = self.client.delete(
            f"{self.calendar_url}{event.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertTrue(
            SchoolCalendarEvent.objects.filter(id=event.id).exists()
        )

    def test_teacher_cannot_update_calendar_event(self):
        teacher, _ = self.create_user_with_role(
            "updatecalendarteacher@example.com",
            SchoolMembership.Role.TEACHER,
        )

        event = self.create_event()

        self.client.force_authenticate(user=teacher)

        response = self.client.patch(
            f"{self.calendar_url}{event.id}/",
            {"title": "Unauthorized Update"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        event.refresh_from_db()

        self.assertEqual(event.title, "Test Event")

    # --------------------------------------------------
    # EVENT RETRIEVAL AND MANAGEMENT
    # --------------------------------------------------

    def test_owner_can_retrieve_calendar_event(self):
        event = self.create_event()

        response = self.client.get(
            f"{self.calendar_url}{event.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data["id"], str(event.id))

    def test_owner_can_update_calendar_event(self):
        event = self.create_event()

        response = self.client.patch(
            f"{self.calendar_url}{event.id}/",
            {"title": "Updated School Event"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        event.refresh_from_db()

        self.assertEqual(event.title, "Updated School Event")
        self.assertEqual(event.updated_by, self.owner)

    def test_owner_can_delete_calendar_event(self):
        event = self.create_event()

        response = self.client.delete(
            f"{self.calendar_url}{event.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            SchoolCalendarEvent.objects.filter(id=event.id).exists()
        )

    # --------------------------------------------------
    # SCHOOL DATA ISOLATION
    # --------------------------------------------------

    def test_school_cannot_view_another_school_event(self):
        another_school = School.objects.create(
            name="Another Calendar School",
            status=School.Status.ACTIVE,
        )

        another_event = SchoolCalendarEvent.objects.create(
            school=another_school,
            title="Private School Event",
            event_type=SchoolCalendarEvent.EventType.EXAM,
            start_date=date(2026, 11, 20),
            end_date=date(2026, 11, 20),
            attendance_rule=(
                SchoolCalendarEvent.AttendanceRule.REQUIRED
            ),
        )

        response = self.client.get(
            f"{self.calendar_url}{another_event.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_school_cannot_modify_another_school_event(self):
        another_school = School.objects.create(
            name="Another School",
            status=School.Status.ACTIVE,
        )

        another_event = SchoolCalendarEvent.objects.create(
            school=another_school,
            title="Private Event",
            event_type=SchoolCalendarEvent.EventType.EXAM,
            start_date=date(2026, 11, 20),
            end_date=date(2026, 11, 20),
            attendance_rule=(
                SchoolCalendarEvent.AttendanceRule.REQUIRED
            ),
        )

        response = self.client.delete(
            f"{self.calendar_url}{another_event.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.assertTrue(
            SchoolCalendarEvent.objects.filter(
                id=another_event.id
            ).exists()
        )

    # --------------------------------------------------
    # DATE FILTERING
    # --------------------------------------------------

    def test_calendar_filters_events_by_date_range(self):
        self.create_event(
            title="November Event",
            start_date=date(2026, 11, 16),
            end_date=date(2026, 11, 18),
        )

        self.create_event(
            title="December Event",
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 12),
        )

        response = self.client.get(
            self.calendar_url,
            {
                "start_date": "2026-11-15",
                "end_date": "2026-11-30",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]["title"],
            "November Event",
        )

    # --------------------------------------------------
    # EVENT VALIDATION
    # --------------------------------------------------

    def test_overlapping_calendar_events_are_rejected(self):
        self.create_event(
            title="Existing Event",
            start_date=date(2026, 11, 16),
            end_date=date(2026, 11, 18),
        )

        response = self.client.post(
            self.calendar_url,
            self.get_event_payload(
                title="Overlapping Event",
                start_date="2026-11-17",
                end_date="2026-11-20",
            ),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            SchoolCalendarEvent.objects.count(),
            1,
        )

    def test_event_end_date_cannot_be_before_start_date(self):
        response = self.client.post(
            self.calendar_url,
            self.get_event_payload(
                start_date="2026-11-20",
                end_date="2026-11-16",
            ),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_public_holiday_must_not_require_attendance(self):
        response = self.client.post(
            self.calendar_url,
            self.get_event_payload(
                event_type=SchoolCalendarEvent.EventType.PUBLIC_HOLIDAY,
                attendance_rule=(
                    SchoolCalendarEvent.AttendanceRule.REQUIRED
                ),
            ),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_examination_must_require_attendance(self):
        response = self.client.post(
            self.calendar_url,
            self.get_event_payload(
                attendance_rule=(
                    SchoolCalendarEvent.AttendanceRule.CLOSED
                ),
            ),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # --------------------------------------------------
    # DAY STATUS
    # --------------------------------------------------

    def get_day_status(self, target_date):
        return self.client.get(
            self.day_status_url,
            {"date": target_date},
        )

    def test_normal_weekday_allows_attendance(self):
        response = self.get_day_status("2026-11-10")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(response.data["is_instructional_day"])
        self.assertTrue(response.data["can_mark_attendance"])

    def test_saturday_blocks_attendance_by_default(self):
        response = self.get_day_status("2026-11-14")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(response.data["is_instructional_day"])
        self.assertFalse(response.data["can_mark_attendance"])

        self.assertIn(
            "Weekend",
            response.data["reason"],
        )

    def test_sunday_blocks_attendance_by_default(self):
        response = self.get_day_status("2026-11-15")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(response.data["can_mark_attendance"])

    def test_public_holiday_blocks_attendance(self):
        self.create_event(
            title="Public Holiday",
            event_type=SchoolCalendarEvent.EventType.PUBLIC_HOLIDAY,
            start_date=date(2026, 11, 10),
            end_date=date(2026, 11, 10),
            attendance_rule=SchoolCalendarEvent.AttendanceRule.CLOSED,
        )

        response = self.get_day_status("2026-11-10")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(response.data["can_mark_attendance"])
        self.assertEqual(
            response.data["event"]["title"],
            "Public Holiday",
        )

    def test_midterm_break_blocks_attendance(self):
        self.create_event(
            title="Midterm Break",
            event_type=SchoolCalendarEvent.EventType.MIDTERM_BREAK,
            start_date=date(2026, 11, 9),
            end_date=date(2026, 11, 13),
            attendance_rule=SchoolCalendarEvent.AttendanceRule.CLOSED,
        )

        response = self.get_day_status("2026-11-11")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(response.data["can_mark_attendance"])

    def test_special_saturday_allows_attendance(self):
        self.create_event(
            title="Saturday Lessons",
            event_type=SchoolCalendarEvent.EventType.SPECIAL_SCHOOL_DAY,
            start_date=date(2026, 11, 14),
            end_date=date(2026, 11, 14),
            attendance_rule=SchoolCalendarEvent.AttendanceRule.REQUIRED,
        )

        response = self.get_day_status("2026-11-14")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(response.data["can_mark_attendance"])

    def test_examination_day_allows_attendance(self):
        self.create_event(
            title="Mathematics Examination",
            event_type=SchoolCalendarEvent.EventType.EXAM,
            start_date=date(2026, 11, 16),
            end_date=date(2026, 11, 16),
            attendance_rule=SchoolCalendarEvent.AttendanceRule.REQUIRED,
        )

        response = self.get_day_status("2026-11-16")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(response.data["can_mark_attendance"])

    def test_invalid_day_status_date_is_rejected(self):
        response = self.get_day_status("invalid-date")

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_day_status_requires_date(self):
        response = self.client.get(self.day_status_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # --------------------------------------------------
    # INACTIVE EVENTS
    # --------------------------------------------------

    def test_inactive_holiday_does_not_block_attendance(self):
        self.create_event(
            title="Cancelled Holiday",
            event_type=SchoolCalendarEvent.EventType.PUBLIC_HOLIDAY,
            start_date=date(2026, 11, 10),
            end_date=date(2026, 11, 10),
            attendance_rule=SchoolCalendarEvent.AttendanceRule.CLOSED,
            is_active=False,
        )

        response = self.get_day_status("2026-11-10")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(response.data["can_mark_attendance"])
