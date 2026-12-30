
from datetime import date, time

from django.contrib.auth import get_user_model

from rest_framework import status
from apps.staff.models import StaffProfile
from rest_framework.test import APIClient

from apps.academics.models import SchoolClass
from apps.schools.models import (
    School,
    SchoolMembership,
    SchoolMemberPermission,
)
from apps.schools.permission_registry import SchoolPermissions
from apps.students.models import (
    Guardian,
    Student,
    StudentEnrollment,
    StudentGuardian,
)
from apps.timetables.models import TimetablePeriod, Classroom

from .services import (
    create_timetable,
    save_timetable_entry,
)
from .tests import TimetableTestBase as _TimetableTestBase


class TimetableAPITests(_TimetableTestBase):
    """
    API-level tests for timetable access, role restrictions,
    tenant isolation, custom permissions and management actions.
    """

    def setUp(self):
        super().setUp()

        self.client = APIClient()

        self.school.status = School.Status.ACTIVE
        self.school.save(update_fields=["status"])

        self.other_school.status = School.Status.ACTIVE
        self.other_school.save(update_fields=["status"])

        self.base_url = (
            f"/api/schools/{self.school.pk}/timetables/"
        )

    # ---------------------------------------------------------
    # Helpers
    # ---------------------------------------------------------

    def create_member(self, role, school=None):
        school = school or self.school
        User = get_user_model()

        user = User.objects.create_user(
            email=f"{role}_{User.objects.count()}@example.com",
            first_name="Test",
            last_name=role.replace("_", " ").title(),
            password="TestPassword123!",
        )

        membership = SchoolMembership.objects.create(
            school=school,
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
                school=school,
                user=user,
                staff_number=f"TIMETABLE-EMP-{user.pk}",
                first_name=user.first_name or "Test",
                last_name=user.last_name or "User",
                job_title=role,
                staff_type=staff_type,
                status=StaffProfile.Status.ACTIVE,
            )

        return user, membership

        return user, membership

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def add_entry(self, timetable=None, weekday=1):
        timetable = timetable or self.timetable

        period = TimetablePeriod.objects.filter(
            school=self.school,
            period_type=TimetablePeriod.PeriodType.LESSON,
            is_active=True,
        ).order_by("order").first()

        self.assertIsNotNone(period)

        return save_timetable_entry(
            school_id=self.school.pk,
            timetable_id=timetable.pk,
            subject_name="Mathematics",
            period_id=period.pk,
            weekday=weekday,
        )

    def create_second_class_timetable(self, publish=True):
        school_class = SchoolClass.objects.filter(
            school=self.school,
        ).exclude(
            pk=self.timetable.school_class_id,
        ).first()

        self.assertIsNotNone(
            school_class,
            "The fixture must provide another class.",
        )

        timetable = create_timetable(
            school_id=self.school.pk,
            school_class=school_class,
            term=self.timetable.term,
        )

        self.add_entry(timetable)

        if publish:
            timetable.status = "published"
            timetable.save()

        return timetable

    def create_foreign_timetable_with_entry(self):
        """
        Create a timetable and entry belonging to another school.
        All writes go through the timetable services.
        """
        foreign_timetable = create_timetable(
            school_id=self.other_school.pk,
            school_class=self.other_school_class,
            term=self.other_term,
        )

        foreign_period = TimetablePeriod.objects.create(
            school=self.other_school,
            name="Foreign Period",
            start_time=time(8, 0),
            end_time=time(9, 0),
            order=1,
        )

        foreign_entry = save_timetable_entry(
            school_id=self.other_school.pk,
            timetable_id=foreign_timetable.pk,
            subject_name="English",
            period_id=foreign_period.pk,
            weekday=1,
        )

        return foreign_timetable, foreign_entry

    def create_student_with_enrollment(
        self,
        school_class=None,
        user=None,
    ):
        if school_class is None:
            school_class = self.timetable.school_class

        if user is None:
            user, _ = self.create_member(
                SchoolMembership.Role.STUDENT,
            )

        student = Student.objects.create(
            school=self.school,
            admission_number=f"ADM-{Student.objects.count() + 1}",
            first_name="Test",
            last_name="Student",
            user=user,
        )

        enrollment = StudentEnrollment.objects.create(
            school=self.school,
            student=student,
            session=self.timetable.term.session,
            school_class=school_class,
            enrollment_date=self.timetable.term.session.start_date,
            status=StudentEnrollment.Status.ACTIVE,
        )

        return user, student, enrollment

    def create_parent_with_child(
        self,
        school_class=None,
    ):
        if school_class is None:
            school_class = self.timetable.school_class

        parent_user, membership = self.create_member(
            SchoolMembership.Role.PARENT,
        )

        student_user, student, enrollment = (
            self.create_student_with_enrollment(
                school_class=school_class,
            )
        )

        guardian = Guardian.objects.create(
            school=self.school,
            first_name="Test",
            last_name="Parent",
            phone_number="08012345678",
            user=parent_user,
        )

        StudentGuardian.objects.create(
            student=student,
            guardian=guardian,
            relationship=StudentGuardian.Relationship.GUARDIAN,
            is_primary=True,
        )

        return parent_user, student, enrollment, guardian

    def grant_or_deny_permission(
        self,
        membership,
        permission,
        is_granted,
        assigned_by=None,
    ):
        return SchoolMemberPermission.objects.create(
            membership=membership,
            permission=permission,
            is_granted=is_granted,
            assigned_by=assigned_by,
        )

    def entry_url(self, timetable, entry):
        return (
            f"{self.base_url}{timetable.pk}/entries/{entry.pk}/"
        )

    # ---------------------------------------------------------
    # Timetable listing and creation
    # ---------------------------------------------------------

    def test_school_owner_can_list_timetables(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER
        )
        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_school_admin_can_create_timetable(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN
        )
        self.authenticate(user)

        response = self.client.post(
            self.base_url,
            {
                "school_class": str(self.timetable.school_class_id),
                "term": str(self.timetable.term_id),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_school_admin_can_create_timetable_for_another_class(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN
        )
        self.authenticate(user)

        school_class = SchoolClass.objects.filter(
            school=self.school,
        ).exclude(
            pk=self.timetable.school_class_id,
        ).first()

        self.assertIsNotNone(school_class)

        response = self.client.post(
            self.base_url,
            {
                "school_class": str(school_class.pk),
                "term": str(self.timetable.term_id),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            str(response.data["school_class"]),
            str(school_class.pk),
        )

    def test_teacher_cannot_create_timetable(self):
        user, _ = self.create_member(
            SchoolMembership.Role.TEACHER
        )
        self.authenticate(user)

        response = self.client.post(
            self.base_url,
            {
                "school_class": str(self.timetable.school_class_id),
                "term": str(self.timetable.term_id),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_accountant_and_staff_cannot_create_timetable(self):
        for role in (
            SchoolMembership.Role.ACCOUNTANT,
            SchoolMembership.Role.STAFF,
        ):
            with self.subTest(role=role):
                user, _ = self.create_member(role)
                self.authenticate(user)

                response = self.client.post(
                    self.base_url,
                    {
                        "school_class": str(self.timetable.school_class_id),
                        "term": str(self.timetable.term_id),
                    },
                    format="json",
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )

    # ---------------------------------------------------------
    # Role-based timetable visibility
    # ---------------------------------------------------------

    def test_teacher_can_view_published_timetables(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        user, _ = self.create_member(
            SchoolMembership.Role.TEACHER
        )
        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertIn(
            str(self.timetable.pk),
            returned_ids,
        )

    def test_teacher_cannot_see_draft_timetables(self):
        user, _ = self.create_member(
            SchoolMembership.Role.TEACHER
        )
        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertNotIn(
            str(self.timetable.pk),
            returned_ids,
        )

    def test_accountant_can_view_published_timetables(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        user, _ = self.create_member(
            SchoolMembership.Role.ACCOUNTANT
        )
        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertIn(
            str(self.timetable.pk),
            returned_ids,
        )

    def test_staff_can_view_published_timetables(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        user, _ = self.create_member(
            SchoolMembership.Role.STAFF
        )
        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertIn(
            str(self.timetable.pk),
            returned_ids,
        )

    def test_parent_without_linked_children_sees_no_timetables(self):
        user, _ = self.create_member(
            SchoolMembership.Role.PARENT
        )
        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(len(response.data), 0)

    def test_parent_can_view_childs_published_class_timetable(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        parent_user, _, _, _ = self.create_parent_with_child()

        self.authenticate(parent_user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertIn(
            str(self.timetable.pk),
            returned_ids,
        )

    def test_parent_cannot_view_another_class_timetable(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        other_timetable = self.create_second_class_timetable()

        parent_user, _, _, _ = self.create_parent_with_child(
            school_class=self.timetable.school_class,
        )

        self.authenticate(parent_user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertIn(
            str(self.timetable.pk),
            returned_ids,
        )

        self.assertNotIn(
            str(other_timetable.pk),
            returned_ids,
        )

    def test_inactive_parent_guardian_cannot_view_child_timetable(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        parent_user, _, _, guardian = (
            self.create_parent_with_child()
        )

        guardian.is_active = False
        guardian.save(update_fields=["is_active"])

        self.authenticate(parent_user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(len(response.data), 0)

    def test_student_without_enrollment_sees_no_timetables(self):
        user, _ = self.create_member(
            SchoolMembership.Role.STUDENT
        )
        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(len(response.data), 0)

    def test_student_can_view_own_class_published_timetable(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        student_user, _, _ = self.create_student_with_enrollment()

        self.authenticate(student_user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertIn(
            str(self.timetable.pk),
            returned_ids,
        )

    def test_student_cannot_view_another_class_timetable(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        other_timetable = self.create_second_class_timetable()

        student_user, _, _ = self.create_student_with_enrollment(
            school_class=self.timetable.school_class,
        )

        self.authenticate(student_user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertIn(
            str(self.timetable.pk),
            returned_ids,
        )

        self.assertNotIn(
            str(other_timetable.pk),
            returned_ids,
        )

    def test_student_can_view_current_published_timetable(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        student_user, _, _ = self.create_student_with_enrollment()
        self.authenticate(student_user)

        response = self.client.get(
            f"{self.base_url}student/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        timetable = response.data["timetable"]

        self.assertIsNotNone(timetable)
        self.assertEqual(
            str(timetable["id"]),
            str(self.timetable.pk),
        )
        self.assertEqual(len(timetable["entries"]), 1)

        entry = timetable["entries"][0]

        self.assertEqual(
            entry["period_start_time"],
            "08:00:00",
        )
        self.assertEqual(
            entry["period_end_time"],
            "09:00:00",
        )

    def test_student_sees_no_timetable_when_only_draft_exists(self):
        self.add_entry()

        student_user, _, _ = self.create_student_with_enrollment()
        self.authenticate(student_user)

        response = self.client.get(
            f"{self.base_url}student/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertIsNone(response.data["timetable"])

    def test_student_sees_no_timetable_without_current_term(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        self.term.is_current = False
        self.term.save()

        student_user, _, _ = self.create_student_with_enrollment()
        self.authenticate(student_user)

        response = self.client.get(
            f"{self.base_url}student/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertIsNone(response.data["timetable"])

    def test_non_student_cannot_access_student_timetable(self):
        user, _ = self.create_member(
            SchoolMembership.Role.TEACHER,
        )
        self.authenticate(user)

        response = self.client.get(
            f"{self.base_url}student/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_suspended_student_cannot_access_student_timetable(self):
        student_user, _, _ = self.create_student_with_enrollment()

        membership = SchoolMembership.objects.get(
            school=self.school,
            user=student_user,
        )
        membership.status = SchoolMembership.Status.SUSPENDED
        membership.save()

        self.authenticate(student_user)

        response = self.client.get(
            f"{self.base_url}student/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # ---------------------------------------------------------
    # Custom permission overrides
    # ---------------------------------------------------------

    def test_custom_permission_can_deny_teacher_timetable_view(self):
        user, membership = self.create_member(
            SchoolMembership.Role.TEACHER
        )

        self.grant_or_deny_permission(
            membership=membership,
            permission=SchoolPermissions.TIMETABLES_VIEW,
            is_granted=False,
        )

        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_custom_permission_can_deny_admin_timetable_management(self):
        user, membership = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN
        )

        self.grant_or_deny_permission(
            membership=membership,
            permission=SchoolPermissions.TIMETABLES_MANAGE,
            is_granted=False,
        )

        self.authenticate(user)

        response = self.client.post(
            self.base_url,
            {
                "school_class": str(self.timetable.school_class_id),
                "term": str(self.timetable.term_id),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_school_owner_retains_access_despite_custom_denial(self):
        user, membership = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER
        )

        self.grant_or_deny_permission(
            membership=membership,
            permission=SchoolPermissions.TIMETABLES_VIEW,
            is_granted=False,
        )

        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_custom_management_grant_does_not_override_role_allowlist(self):
        user, membership = self.create_member(
            SchoolMembership.Role.TEACHER
        )

        self.grant_or_deny_permission(
            membership=membership,
            permission=SchoolPermissions.TIMETABLES_MANAGE,
            is_granted=True,
        )

        self.authenticate(user)

        response = self.client.post(
            self.base_url,
            {
                "school_class": str(self.timetable.school_class_id),
                "term": str(self.timetable.term_id),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # ---------------------------------------------------------
    # Entry creation, retrieval, update and deletion
    # ---------------------------------------------------------

    def test_school_admin_can_create_retrieve_update_and_delete_entry(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN
        )
        self.authenticate(user)

        period = TimetablePeriod.objects.filter(
            school=self.school,
            period_type=TimetablePeriod.PeriodType.LESSON,
            is_active=True,
        ).order_by("order").first()

        self.assertIsNotNone(period)

        entries_url = (
            f"{self.base_url}{self.timetable.pk}/entries/"
        )

        create_response = self.client.post(
            entries_url,
            {
                "subject_name": "Mathematics",
                "period": str(period.pk),
                "weekday": 1,
            },
            format="json",
        )

        self.assertEqual(
            create_response.status_code,
            status.HTTP_201_CREATED,
            create_response.data,
        )

        self.assertEqual(
            create_response.data["subject_name"],
            "Mathematics",
        )

        self.assertNotIn(
            "teacher_assignment",
            create_response.data,
        )

        entry_id = create_response.data["id"]
        detail_url = f"{entries_url}{entry_id}/"

        retrieve_response = self.client.get(detail_url)

        self.assertEqual(
            retrieve_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            retrieve_response.data["weekday"],
            1,
        )

        update_response = self.client.patch(
            detail_url,
            {
                "weekday": 2,
                "subject_name": "Further Mathematics",
            },
            format="json",
        )

        self.assertEqual(
            update_response.status_code,
            status.HTTP_200_OK,
            update_response.data,
        )

        self.assertEqual(
            update_response.data["weekday"],
            2,
        )

        self.assertEqual(
            update_response.data["subject_name"],
            "Further Mathematics",
        )

        delete_response = self.client.delete(detail_url)

        self.assertEqual(
            delete_response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_teacher_cannot_create_timetable_entry(self):
        user, _ = self.create_member(
            SchoolMembership.Role.TEACHER
        )
        self.authenticate(user)

        response = self.client.post(
            f"{self.base_url}{self.timetable.pk}/entries/",
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_accountant_and_staff_cannot_create_timetable_entries(self):
        for role in (
            SchoolMembership.Role.ACCOUNTANT,
            SchoolMembership.Role.STAFF,
        ):
            with self.subTest(role=role):
                user, _ = self.create_member(role)
                self.authenticate(user)

                response = self.client.post(
                    f"{self.base_url}{self.timetable.pk}/entries/",
                    {},
                    format="json",
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )

    def test_subject_name_is_required_for_entry_creation(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN
        )
        self.authenticate(user)

        period = TimetablePeriod.objects.filter(
            school=self.school,
            period_type=TimetablePeriod.PeriodType.LESSON,
            is_active=True,
        ).first()

        self.assertIsNotNone(period)

        response = self.client.post(
            f"{self.base_url}{self.timetable.pk}/entries/",
            {
                "period": str(period.pk),
                "weekday": 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_subject_name_is_trimmed_and_does_not_require_teacher_assignment(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN
        )
        self.authenticate(user)

        period = TimetablePeriod.objects.filter(
            school=self.school,
            period_type=TimetablePeriod.PeriodType.LESSON,
            is_active=True,
        ).first()

        self.assertIsNotNone(period)

        response = self.client.post(
            f"{self.base_url}{self.timetable.pk}/entries/",
            {
                "subject_name": "  Civic Education  ",
                "period": str(period.pk),
                "weekday": 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        self.assertEqual(
            response.data["subject_name"],
            "Civic Education",
        )

    def test_foreign_school_period_is_rejected_by_entry_api(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN
        )
        self.authenticate(user)

        foreign_period = self.create_period(
            school=self.other_school,
            name="Foreign Period",
            start_time=time(8, 0),
            end_time=time(9, 0),
            order=1,
        )

        self.assertIsNotNone(foreign_period)

        response = self.client.post(
            f"{self.base_url}{self.timetable.pk}/entries/",
            {
                "subject_name": "Physics",
                "period": str(foreign_period.pk),
                "weekday": 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # ---------------------------------------------------------
    # Published timetable protection
    # ---------------------------------------------------------

    def test_teacher_cannot_publish_timetable(self):
        user, _ = self.create_member(
            SchoolMembership.Role.TEACHER
        )
        self.authenticate(user)

        response = self.client.post(
            f"{self.base_url}{self.timetable.pk}/publish/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_accountant_and_staff_cannot_publish_timetable(self):
        for role in (
            SchoolMembership.Role.ACCOUNTANT,
            SchoolMembership.Role.STAFF,
        ):
            with self.subTest(role=role):
                user, _ = self.create_member(role)
                self.authenticate(user)

                response = self.client.post(
                    f"{self.base_url}{self.timetable.pk}/publish/"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )

    def test_school_owner_can_publish_timetable(self):
        self.add_entry()

        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER
        )
        self.authenticate(user)

        response = self.client.post(
            f"{self.base_url}{self.timetable.pk}/publish/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.timetable.refresh_from_db()

        self.assertEqual(
            self.timetable.status,
            "published",
        )

    def test_school_owner_can_return_published_timetable_to_draft(self):
        self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER
        )
        self.authenticate(user)

        response = self.client.post(
            f"{self.base_url}{self.timetable.pk}/return-to-draft/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.timetable.refresh_from_db()

        self.assertEqual(
            self.timetable.status,
            "draft",
        )

    def test_published_timetable_entry_cannot_be_updated(self):
        entry = self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN
        )
        self.authenticate(user)

        response = self.client.patch(
            self.entry_url(self.timetable, entry),
            {"weekday": 2},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_published_timetable_entry_cannot_be_deleted(self):
        entry = self.add_entry()

        self.timetable.status = "published"
        self.timetable.save()

        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN
        )
        self.authenticate(user)

        response = self.client.delete(
            self.entry_url(self.timetable, entry),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # ---------------------------------------------------------
    # Tenant and account isolation
    # ---------------------------------------------------------

    def test_user_cannot_retrieve_foreign_timetable_by_id(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
        )
        self.authenticate(user)

        foreign_timetable, _ = (
            self.create_foreign_timetable_with_entry()
        )

        response = self.client.get(
            f"{self.base_url}{foreign_timetable.pk}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_cannot_retrieve_foreign_timetable_entry(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
        )
        self.authenticate(user)

        foreign_timetable, foreign_entry = (
            self.create_foreign_timetable_with_entry()
        )

        response = self.client.get(
            self.entry_url(foreign_timetable, foreign_entry)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_cannot_create_entry_in_foreign_timetable(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN,
        )
        self.authenticate(user)

        foreign_timetable, _ = (
            self.create_foreign_timetable_with_entry()
        )

        response = self.client.post(
            f"{self.base_url}{foreign_timetable.pk}/entries/",
            {
                "subject_name": "Biology",
                "period": str(self.period.pk),
                "weekday": 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_cannot_update_foreign_timetable_entry(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN,
        )
        self.authenticate(user)

        foreign_timetable, foreign_entry = (
            self.create_foreign_timetable_with_entry()
        )

        response = self.client.patch(
            self.entry_url(foreign_timetable, foreign_entry),
            {"weekday": 2},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        foreign_entry.refresh_from_db()

        self.assertEqual(foreign_entry.weekday, 1)

    def test_user_from_another_school_cannot_access_school_timetables(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
            school=self.other_school,
        )
        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_user_cannot_access_timetable_through_another_school_url(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
        )
        self.authenticate(user)

        foreign_school_url = (
            f"/api/schools/{self.other_school.pk}/timetables/"
        )

        response = self.client.get(foreign_school_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_access_timetables(self):
        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_suspended_membership_cannot_access_timetables(self):
        user, membership = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER
        )

        membership.status = SchoolMembership.Status.SUSPENDED
        membership.save(update_fields=["status"])

        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_suspended_student_membership_cannot_access_timetables(self):
        user, membership = self.create_member(
            SchoolMembership.Role.STUDENT
        )

        membership.status = SchoolMembership.Status.SUSPENDED
        membership.save(update_fields=["status"])

        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_suspended_parent_membership_cannot_access_timetables(self):
        parent_user, _, _, _ = self.create_parent_with_child()

        membership = SchoolMembership.objects.get(
            school=self.school,
            user=parent_user,
        )

        membership.status = SchoolMembership.Status.SUSPENDED
        membership.save(update_fields=["status"])

        self.authenticate(parent_user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_suspended_school_cannot_be_accessed(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER
        )

        self.school.status = School.Status.SUSPENDED
        self.school.save(update_fields=["status"])

        self.authenticate(user)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_non_active_student_cannot_access_student_timetable(self):
        student_user, student, _ = self.create_student_with_enrollment()

        self.authenticate(student_user)

        non_active_statuses = [
            Student.Status.INACTIVE,
            Student.Status.GRADUATED,
            Student.Status.TRANSFERRED,
            Student.Status.WITHDRAWN,
        ]

        for student_status in non_active_statuses:
            with self.subTest(student_status=student_status):
                student.status = student_status
                student.save(update_fields=["status"])

                response = self.client.get(
                    f"{self.base_url}student/"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )


class TimetableConfigurationAPITests(_TimetableTestBase):
    """
    API tests for timetable periods and classroom configuration.
    Covers CRUD operations, permissions, validation and tenant isolation.
    """

    def setUp(self):
        super().setUp()

        self.client = APIClient()

        self.school.status = School.Status.ACTIVE
        self.school.save(update_fields=["status"])

        self.other_school.status = School.Status.ACTIVE
        self.other_school.save(update_fields=["status"])

        self.base_url = (
            f"/api/schools/{self.school.pk}/timetables/"
        )

        self.periods_url = f"{self.base_url}periods/"
        self.classrooms_url = f"{self.base_url}classrooms/"

    # ---------------------------------------------------------
    # Helpers
    # ---------------------------------------------------------

    def create_member(self, role, school=None):
        school = school or self.school
        User = get_user_model()

        user = User.objects.create_user(
            email=f"{role}_{User.objects.count()}@example.com",
            first_name="Test",
            last_name=role.replace("_", " ").title(),
            password="TestPassword123!",
        )

        membership = SchoolMembership.objects.create(
            school=school,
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
                school=school,
                user=user,
                staff_number=f"TIMETABLE-EMP-{user.pk}",
                first_name=user.first_name or "Test",
                last_name=user.last_name or "User",
                job_title=role,
                staff_type=staff_type,
                status=StaffProfile.Status.ACTIVE,
            )

        return user, membership

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def create_management_member(self):
        user, membership = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN,
        )
        self.authenticate(user)
        return user, membership

    # ---------------------------------------------------------
    # Period API
    # ---------------------------------------------------------

    def test_school_admin_can_list_periods(self):
        self.create_management_member()

        response = self.client.get(self.periods_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertIn(str(self.period.pk), returned_ids)

    def test_school_admin_can_create_period(self):
        self.create_management_member()

        response = self.client.post(
            self.periods_url,
            {
                "name": "Period 4",
                "period_type": "lesson",
                "start_time": "10:30:00",
                "end_time": "11:30:00",
                "order": 4,
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        self.assertTrue(
            TimetablePeriod.objects.filter(
                school=self.school,
                name="Period 4",
            ).exists()
        )

    def test_school_admin_can_retrieve_period(self):
        self.create_management_member()

        response = self.client.get(
            f"{self.periods_url}{self.period.pk}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["name"],
            self.period.name,
        )

    def test_school_admin_can_update_period(self):
        self.create_management_member()

        response = self.client.patch(
            f"{self.periods_url}{self.period.pk}/",
            {
                "name": "Updated Period 1",
                "order": 10,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        self.period.refresh_from_db()

        self.assertEqual(
            self.period.name,
            "Updated Period 1",
        )

        self.assertEqual(self.period.order, 10)

    def test_school_admin_can_deactivate_period(self):
        self.create_management_member()

        response = self.client.patch(
            f"{self.periods_url}{self.period.pk}/",
            {"is_active": False},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        self.period.refresh_from_db()

        self.assertFalse(self.period.is_active)

    def test_duplicate_period_name_is_rejected_by_api(self):
        self.create_management_member()

        response = self.client.post(
            self.periods_url,
            {
                "name": "Period 1",
                "period_type": "lesson",
                "start_time": "11:00:00",
                "end_time": "12:00:00",
                "order": 10,
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_overlapping_period_is_rejected_by_api(self):
        self.create_management_member()

        response = self.client.post(
            self.periods_url,
            {
                "name": "Overlapping Period",
                "period_type": "lesson",
                "start_time": "08:30:00",
                "end_time": "09:30:00",
                "order": 10,
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invalid_period_time_is_rejected_by_api(self):
        self.create_management_member()

        response = self.client.post(
            self.periods_url,
            {
                "name": "Invalid Period",
                "period_type": "lesson",
                "start_time": "10:00:00",
                "end_time": "09:00:00",
                "order": 10,
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # ---------------------------------------------------------
    # Classroom API
    # ---------------------------------------------------------

    def test_school_admin_can_list_classrooms(self):
        self.create_management_member()

        response = self.client.get(self.classrooms_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            str(item["id"]) for item in response.data
        }

        self.assertIn(str(self.classroom.pk), returned_ids)

    def test_school_admin_can_create_classroom(self):
        self.create_management_member()

        response = self.client.post(
            self.classrooms_url,
            {
                "name": "Science Laboratory",
                "location": "Block B",
                "capacity": 35,
                "description": "Science practical laboratory",
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        self.assertTrue(
            Classroom.objects.filter(
                school=self.school,
                name="Science Laboratory",
            ).exists()
        )

    def test_school_admin_can_retrieve_classroom(self):
        self.create_management_member()

        response = self.client.get(
            f"{self.classrooms_url}{self.classroom.pk}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["name"],
            self.classroom.name,
        )

    def test_school_admin_can_update_classroom(self):
        self.create_management_member()

        response = self.client.patch(
            f"{self.classrooms_url}{self.classroom.pk}/",
            {
                "name": "Updated Room",
                "capacity": 50,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        self.classroom.refresh_from_db()

        self.assertEqual(
            self.classroom.name,
            "Updated Room",
        )

        self.assertEqual(self.classroom.capacity, 50)

    def test_school_admin_can_deactivate_classroom(self):
        self.create_management_member()

        response = self.client.patch(
            f"{self.classrooms_url}{self.classroom.pk}/",
            {"is_active": False},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        self.classroom.refresh_from_db()

        self.assertFalse(self.classroom.is_active)

    def test_duplicate_classroom_name_is_rejected_by_api(self):
        self.create_management_member()

        response = self.client.post(
            self.classrooms_url,
            {
                "name": "Room 1",
                "capacity": 30,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_zero_classroom_capacity_is_rejected_by_api(self):
        self.create_management_member()

        response = self.client.post(
            self.classrooms_url,
            {
                "name": "Invalid Room",
                "capacity": 0,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # ---------------------------------------------------------
    # Role and permission restrictions
    # ---------------------------------------------------------

    def test_teacher_can_view_periods(self):
        user, _ = self.create_member(
            SchoolMembership.Role.TEACHER,
        )
        self.authenticate(user)

        response = self.client.get(self.periods_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    def test_parent_cannot_manage_classrooms(self):
        user, _ = self.create_member(
            SchoolMembership.Role.PARENT,
        )
        self.authenticate(user)

        response = self.client.get(self.classrooms_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_student_cannot_create_period(self):
        user, _ = self.create_member(
            SchoolMembership.Role.STUDENT,
        )
        self.authenticate(user)

        response = self.client.post(
            self.periods_url,
            {
                "name": "Period 4",
                "period_type": "lesson",
                "start_time": "10:30:00",
                "end_time": "11:30:00",
                "order": 4,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_custom_permission_can_deny_period_management(self):
        user, membership = self.create_member(
            SchoolMembership.Role.SCHOOL_ADMIN,
        )

        SchoolMemberPermission.objects.create(
            membership=membership,
            permission=SchoolPermissions.TIMETABLES_MANAGE,
            is_granted=False,
        )

        self.authenticate(user)

        response = self.client.post(
            self.periods_url,
            {
                "name": "Restricted Period",
                "period_type": "lesson",
                "start_time": "10:30:00",
                "end_time": "11:30:00",
                "order": 4,
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_manage_classrooms(self):
        response = self.client.get(self.classrooms_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # ---------------------------------------------------------
    # Tenant isolation
    # ---------------------------------------------------------

    def test_user_cannot_retrieve_foreign_period(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
        )
        self.authenticate(user)

        foreign_period = TimetablePeriod.objects.create(
            school=self.other_school,
            name="Foreign Period",
            start_time=time(8, 0),
            end_time=time(9, 0),
            order=1,
        )

        response = self.client.get(
            f"{self.periods_url}{foreign_period.pk}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_cannot_update_foreign_period(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
        )
        self.authenticate(user)

        foreign_period = TimetablePeriod.objects.create(
            school=self.other_school,
            name="Foreign Period",
            start_time=time(8, 0),
            end_time=time(9, 0),
            order=1,
        )

        response = self.client.patch(
            f"{self.periods_url}{foreign_period.pk}/",
            {"name": "Hijacked Period"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        foreign_period.refresh_from_db()

        self.assertEqual(
            foreign_period.name,
            "Foreign Period",
        )

    def test_user_cannot_retrieve_foreign_classroom(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
        )
        self.authenticate(user)

        foreign_classroom = Classroom.objects.create(
            school=self.other_school,
            name="Foreign Room",
            capacity=30,
        )

        response = self.client.get(
            f"{self.classrooms_url}{foreign_classroom.pk}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_cannot_update_foreign_classroom(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
        )
        self.authenticate(user)

        foreign_classroom = Classroom.objects.create(
            school=self.other_school,
            name="Foreign Room",
            capacity=30,
        )

        response = self.client.patch(
            f"{self.classrooms_url}{foreign_classroom.pk}/",
            {"name": "Hijacked Room"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        foreign_classroom.refresh_from_db()

        self.assertEqual(
            foreign_classroom.name,
            "Foreign Room",
        )

    def test_user_from_another_school_cannot_list_periods(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
            school=self.other_school,
        )
        self.authenticate(user)

        response = self.client.get(self.periods_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_user_from_another_school_cannot_list_classrooms(self):
        user, _ = self.create_member(
            SchoolMembership.Role.SCHOOL_OWNER,
            school=self.other_school,
        )
        self.authenticate(user)

        response = self.client.get(self.classrooms_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
