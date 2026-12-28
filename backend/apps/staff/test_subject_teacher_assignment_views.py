
from datetime import date

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import (
    AcademicSession,
    ClassLevel,
    SchoolClass,
    Subject,
)
from apps.schools.models import School, SchoolMembership
from apps.staff.models import StaffProfile, SubjectTeacherAssignment


User = get_user_model()


class SubjectTeacherAssignmentAPITests(APITestCase):

    def setUp(self):
        self.school = School.objects.create(
            name="Subject Assignment Test School",
            status=School.Status.ACTIVE,
        )

        self.other_school = School.objects.create(
            name="Another Subject Assignment School",
            status=School.Status.ACTIVE,
        )

        self.admin = self.create_user("subject-admin@example.com")
        self.principal = self.create_user("subject-principal@example.com")
        self.teacher_user = self.create_user("subject-teacher@example.com")

        self.create_membership(
            self.admin,
            self.school,
            SchoolMembership.Role.SCHOOL_ADMIN,
        )

        self.create_membership(
            self.principal,
            self.school,
            SchoolMembership.Role.PRINCIPAL,
        )

        self.create_membership(
            self.teacher_user,
            self.school,
            SchoolMembership.Role.TEACHER,
        )

        self.session = self.create_session(
            self.school,
            "2026/2027",
        )

        self.other_session = self.create_session(
            self.other_school,
            "2026/2027",
        )

        self.school_class = self.create_school_class(
            self.school,
            "JSS 1",
            "A",
        )

        self.other_school_class = self.create_school_class(
            self.other_school,
            "JSS 1",
            "A",
        )

        self.subject = Subject.objects.create(
            school=self.school,
            name="Mathematics",
            code="MATH",
        )

        self.other_subject = Subject.objects.create(
            school=self.other_school,
            name="Mathematics",
            code="MATH",
        )

        self.teacher = self.create_staff_profile(
            self.school,
            "STF001",
            staff_type=StaffProfile.StaffType.TEACHING,
        )

        self.second_teacher = self.create_staff_profile(
            self.school,
            "STF002",
            staff_type=StaffProfile.StaffType.TEACHING,
            first_name="Jane",
            last_name="Smith",
        )

        self.other_school_teacher = self.create_staff_profile(
            self.other_school,
            "STF001",
            staff_type=StaffProfile.StaffType.TEACHING,
        )

        self.non_teaching_staff = self.create_staff_profile(
            self.school,
            "STF003",
            staff_type=StaffProfile.StaffType.NON_TEACHING,
            job_title="Accountant",
        )

        self.list_url = (
            f"/api/schools/{self.school.id}/staff/subject-teacher-assignments/"
        )

        self.client.force_authenticate(user=self.admin)

    def create_user(self, email):
        return User.objects.create_user(
            email=email,
            password="TestPassword123!",
            first_name="Test",
            last_name="User",
        )

    def create_membership(self, user, school, role):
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
                staff_number=f"SUBJECT-EMP-{user.pk}",
                first_name=user.first_name or "Test",
                last_name=user.last_name or "User",
                job_title=role,
                staff_type=staff_type,
                status=StaffProfile.Status.ACTIVE,
            )

        return membership

    def create_session(self, school, name):
        return AcademicSession.objects.create(
            school=school,
            name=name,
            start_date=date(2026, 9, 1),
            end_date=date(2027, 7, 31),
            is_current=True,
        )

    def create_school_class(self, school, level_name, section_name):
        class_level = ClassLevel.objects.create(
            school=school,
            name=level_name,
            category=ClassLevel.Category.JUNIOR_SECONDARY,
        )

        return SchoolClass.objects.create(
            school=school,
            class_level=class_level,
            section_name=section_name,
            capacity=40,
        )

    def create_staff_profile(
        self,
        school,
        staff_number,
        staff_type,
        first_name="John",
        last_name="Doe",
        job_title="Teacher",
        **kwargs,
    ):
        return StaffProfile.objects.create(
            school=school,
            staff_number=staff_number,
            first_name=first_name,
            last_name=last_name,
            job_title=job_title,
            staff_type=staff_type,
            **kwargs,
        )

    def detail_url(self, assignment):
        return f"{self.list_url}{assignment.id}/"

    def assignment_payload(
        self,
        staff=None,
        subject=None,
        school_class=None,
        session=None,
    ):
        return {
            "staff": str((staff or self.teacher).id),
            "subject": str((subject or self.subject).id),
            "school_class": str((school_class or self.school_class).id),
            "session": str((session or self.session).id),
        }

    def response_items(self, response):
        if isinstance(response.data, dict):
            return response.data.get("results", [])

        return response.data

    def create_assignment(self, **overrides):
        payload = self.assignment_payload(**overrides)
        return self.client.post(self.list_url, payload, format="json")

    def test_admin_can_create_subject_teacher_assignment(self):
        response = self.create_assignment()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(SubjectTeacherAssignment.objects.count(), 1)

        assignment = SubjectTeacherAssignment.objects.get()

        self.assertEqual(assignment.school, self.school)
        self.assertEqual(assignment.staff, self.teacher)
        self.assertEqual(assignment.subject, self.subject)
        self.assertEqual(assignment.school_class, self.school_class)
        self.assertEqual(assignment.session, self.session)

    def test_admin_can_list_subject_teacher_assignments(self):
        assignment = SubjectTeacherAssignment.objects.create(
            school=self.school,
            staff=self.teacher,
            subject=self.subject,
            school_class=self.school_class,
            session=self.session,
        )

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        items = self.response_items(response)

        self.assertEqual(len(items), 1)
        self.assertEqual(str(items[0]["id"]), str(assignment.id))

    def test_admin_can_retrieve_subject_teacher_assignment(self):
        assignment = SubjectTeacherAssignment.objects.create(
            school=self.school,
            staff=self.teacher,
            subject=self.subject,
            school_class=self.school_class,
            session=self.session,
        )

        response = self.client.get(self.detail_url(assignment))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(str(response.data["id"]), str(assignment.id))
        self.assertEqual(str(response.data["staff"]), str(self.teacher.id))
        self.assertEqual(str(response.data["subject"]), str(self.subject.id))

    def test_admin_can_update_subject_teacher_assignment(self):
        assignment = SubjectTeacherAssignment.objects.create(
            school=self.school,
            staff=self.teacher,
            subject=self.subject,
            school_class=self.school_class,
            session=self.session,
        )

        response = self.client.patch(
            self.detail_url(assignment),
            {"staff": str(self.second_teacher.id)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        assignment.refresh_from_db()

        self.assertEqual(assignment.staff, self.second_teacher)

    def test_same_teacher_cannot_receive_duplicate_subject_assignment(self):
        SubjectTeacherAssignment.objects.create(
            school=self.school,
            staff=self.teacher,
            subject=self.subject,
            school_class=self.school_class,
            session=self.session,
        )

        response = self.create_assignment()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 1)

    def test_multiple_teachers_can_teach_same_subject_in_same_class(self):
        first_response = self.create_assignment()

        second_response = self.create_assignment(
            staff=self.second_teacher,
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 2)

    def test_inactive_teacher_cannot_receive_new_assignment(self):
        inactive_teacher = self.create_staff_profile(
            self.school,
            "STF004",
            staff_type=StaffProfile.StaffType.TEACHING,
            status=StaffProfile.Status.ON_LEAVE,
        )

        response = self.create_assignment(staff=inactive_teacher)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 0)

    def test_non_teaching_staff_cannot_receive_subject_assignment(self):
        response = self.create_assignment(
            staff=self.non_teaching_staff,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 0)

    def test_teacher_from_another_school_cannot_be_assigned(self):
        response = self.create_assignment(
            staff=self.other_school_teacher,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 0)

    def test_subject_from_another_school_cannot_be_assigned(self):
        response = self.create_assignment(
            subject=self.other_subject,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 0)

    def test_class_from_another_school_cannot_be_assigned(self):
        response = self.create_assignment(
            school_class=self.other_school_class,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 0)

    def test_session_from_another_school_cannot_be_assigned(self):
        response = self.create_assignment(
            session=self.other_session,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 0)

    def test_inactive_subject_cannot_receive_teacher_assignment(self):
        self.subject.is_active = False
        self.subject.save()

        response = self.create_assignment()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 0)

    def test_inactive_class_cannot_receive_subject_assignment(self):
        self.school_class.is_active = False
        self.school_class.save()

        response = self.create_assignment()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(SubjectTeacherAssignment.objects.count(), 0)

    def test_filter_by_session_class_staff_and_subject(self):
        SubjectTeacherAssignment.objects.create(
            school=self.school,
            staff=self.teacher,
            subject=self.subject,
            school_class=self.school_class,
            session=self.session,
        )

        response = self.client.get(
            self.list_url,
            {
                "session": str(self.session.id),
                "school_class": str(self.school_class.id),
                "staff": str(self.teacher.id),
                "subject": str(self.subject.id),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(self.response_items(response)), 1)

    def test_filter_rejects_subject_from_another_school(self):
        response = self.client.get(
            self.list_url,
            {"subject": str(self.other_subject.id)},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_filter_rejects_invalid_uuid(self):
        response = self.client.get(
            self.list_url,
            {"subject": "not-a-valid-uuid"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_assignment_from_another_school_is_not_retrievable(self):
        other_assignment = SubjectTeacherAssignment.objects.create(
            school=self.other_school,
            staff=self.other_school_teacher,
            subject=self.other_subject,
            school_class=self.other_school_class,
            session=self.other_session,
        )

        response = self.client.get(
            f"{self.list_url}{other_assignment.id}/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_principal_can_view_subject_teacher_assignments(self):
        self.client.force_authenticate(user=self.principal)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_principal_cannot_create_subject_teacher_assignments(self):
        self.client.force_authenticate(user=self.principal)

        response = self.create_assignment()

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_teacher_cannot_view_subject_teacher_assignments(self):
        self.client.force_authenticate(user=self.teacher_user)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_view_assignments(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
