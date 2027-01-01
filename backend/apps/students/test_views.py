from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from datetime import date

from apps.academics.models import (
    AcademicSession,
    AcademicTerm,
    ClassLevel,
    SchoolClass,
)

from apps.students.models import StudentEnrollment

from apps.schools.models import School, SchoolMembership
from apps.staff.models import StaffProfile
from apps.students.models import (
    Student,
    Guardian,
    StudentGuardian,
)


User = get_user_model()


class StudentAPITestBase(APITestCase):

    def setUp(self):
        self.school = School.objects.create(
            name="Student API Test School",
            status=School.Status.ACTIVE,
        )

        self.other_school = School.objects.create(
            name="Another Student API Test School",
            status=School.Status.ACTIVE,
        )

        self.admin = self.create_user("admin@example.com")
        self.admin_membership = self.create_membership(
            self.admin,
            self.school,
            SchoolMembership.Role.SCHOOL_ADMIN,
        )

        self.list_url = (
            f"/api/schools/{self.school.id}/students/"
        )

    def create_user(self, email):
        return User.objects.create_user(
            email=email,
            password="TestPassword123!",
            first_name="Test",
            last_name="User",
        )

    def create_membership(
        self,
        user,
        school,
        role,
        membership_status=SchoolMembership.Status.ACTIVE,
    ):
        membership = SchoolMembership.objects.create(
            school=school,
            user=user,
            role=role,
            status=membership_status,
        )

        employee_roles = [
            SchoolMembership.Role.PRINCIPAL,
            SchoolMembership.Role.ACCOUNTANT,
            SchoolMembership.Role.TEACHER,
            SchoolMembership.Role.STAFF,
        ]

        if role in employee_roles and membership_status == SchoolMembership.Status.ACTIVE:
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
                staff_number=f"STUDENT-EMP-{user.pk}",
                first_name=user.first_name or "Test",
                last_name=user.last_name or "User",
                job_title=role,
                staff_type=staff_type,
                status=StaffProfile.Status.ACTIVE,
            )

        return membership

    def create_student(
        self,
        admission_number,
        school=None,
        user=None,
        first_name="John",
        last_name="Doe",
    ):
        return Student.objects.create(
            school=school or self.school,
            admission_number=admission_number,
            first_name=first_name,
            last_name=last_name,
            date_of_birth="2012-05-10",
            gender=Student.Gender.MALE,
            email=f"{admission_number.lower()}@example.com",
            phone_number="08012345678",
            address="Test Street",
            admission_date="2026-09-01",
            notes="Internal student notes",
            user=user,
        )

    def response_items(self, response):
        if isinstance(response.data, dict):
            return response.data.get("results", [])

        return response.data

    def student_detail_url(self, student):
        return (
            f"/api/schools/{self.school.id}/"
            f"students/{student.id}/"
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)


class StudentListAPITests(StudentAPITestBase):

    def test_school_admin_can_list_students(self):
        student = self.create_student("ADM001")

        self.authenticate(self.admin)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        student_ids = [
            str(item["id"])
            for item in self.response_items(response)
        ]

        self.assertIn(str(student.id), student_ids)

    def test_student_list_is_isolated_to_requested_school(self):
        local_student = self.create_student("LOCAL001")

        foreign_student = self.create_student(
            "FOREIGN001",
            school=self.other_school,
        )

        self.authenticate(self.admin)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        student_ids = [
            str(item["id"])
            for item in self.response_items(response)
        ]

        self.assertIn(str(local_student.id), student_ids)
        self.assertNotIn(str(foreign_student.id), student_ids)

    def test_user_without_school_membership_cannot_list_students(self):
        outsider = self.create_user("outsider@example.com")

        self.authenticate(outsider)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_list_students(self):
        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_teacher_can_list_students(self):
        teacher = self.create_user("teacher@example.com")

        self.create_membership(
            teacher,
            self.school,
            SchoolMembership.Role.TEACHER,
        )

        self.authenticate(teacher)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_parent_only_sees_linked_children(self):
        parent = self.create_user("parent@example.com")

        self.create_membership(
            parent,
            self.school,
            SchoolMembership.Role.PARENT,
        )

        linked_child = self.create_student("CHILD001")
        unrelated_child = self.create_student("CHILD002")

        guardian = Guardian.objects.create(
            school=self.school,
            first_name="Parent",
            last_name="User",
            phone_number="08011111111",
            user=parent,
        )

        StudentGuardian.objects.create(
            student=linked_child,
            guardian=guardian,
            relationship=StudentGuardian.Relationship.FATHER,
        )

        self.authenticate(parent)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        student_ids = [
            str(item["id"])
            for item in self.response_items(response)
        ]

        self.assertIn(str(linked_child.id), student_ids)
        self.assertNotIn(str(unrelated_child.id), student_ids)

    def test_student_only_sees_own_profile(self):
        student_user = self.create_user("student@example.com")

        self.create_membership(
            student_user,
            self.school,
            SchoolMembership.Role.STUDENT,
        )

        own_profile = self.create_student(
            "SELF001",
            user=student_user,
        )

        another_profile = self.create_student("OTHER001")

        self.authenticate(student_user)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        student_ids = [
            str(item["id"])
            for item in self.response_items(response)
        ]

        self.assertIn(str(own_profile.id), student_ids)
        self.assertNotIn(str(another_profile.id), student_ids)


class StudentCreationDisabledAPITests(StudentAPITestBase):

    def test_school_admin_cannot_manually_create_student(self):
        self.authenticate(self.admin)

        response = self.client.post(
            self.list_url,
            {
                "admission_number": "NEW001",
                "first_name": "Jane",
                "last_name": "Smith",
                "admission_date": "2026-09-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        self.assertFalse(
            Student.objects.filter(
                school=self.school,
                admission_number="NEW001",
            ).exists()
        )

    def test_accountant_cannot_manually_create_student(self):
        accountant = self.create_user("accountant@example.com")

        self.create_membership(
            accountant,
            self.school,
            SchoolMembership.Role.ACCOUNTANT,
        )

        self.authenticate(accountant)

        response = self.client.post(
            self.list_url,
            {
                "admission_number": "ACCOUNT001",
                "first_name": "Jane",
                "last_name": "Smith",
                "admission_date": "2026-09-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class StudentDetailAPITests(StudentAPITestBase):

    def test_school_admin_can_retrieve_student(self):
        student = self.create_student("DETAIL001")

        self.authenticate(self.admin)

        response = self.client.get(
            self.student_detail_url(student)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            str(response.data["id"]),
            str(student.id),
        )

    def test_school_admin_can_update_student(self):
        student = self.create_student("UPDATE001")

        self.authenticate(self.admin)

        response = self.client.patch(
            self.student_detail_url(student),
            {
                "first_name": "Updated",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        student.refresh_from_db()

        self.assertEqual(
            student.first_name,
            "Updated",
        )

    def test_student_from_another_school_is_not_accessible(self):
        foreign_student = self.create_student(
            "FOREIGNDETAIL001",
            school=self.other_school,
        )

        self.authenticate(self.admin)

        response = self.client.get(
            self.student_detail_url(foreign_student)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_parent_cannot_retrieve_unlinked_child(self):
        parent = self.create_user("parent-detail@example.com")

        self.create_membership(
            parent,
            self.school,
            SchoolMembership.Role.PARENT,
        )

        child = self.create_student("UNLINKED001")

        self.authenticate(parent)

        response = self.client.get(
            self.student_detail_url(child)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_student_cannot_retrieve_another_student_profile(self):
        student_user = self.create_user("student-detail@example.com")

        self.create_membership(
            student_user,
            self.school,
            SchoolMembership.Role.STUDENT,
        )

        another_student = self.create_student("ANOTHER001")

        self.authenticate(student_user)

        response = self.client.get(
            self.student_detail_url(another_student)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_delete_student_is_not_allowed(self):
        student = self.create_student("NODELETE001")

        self.authenticate(self.admin)

        response = self.client.delete(
            self.student_detail_url(student)
        )

        self.assertIn(
            response.status_code,
            [
                status.HTTP_403_FORBIDDEN,
                status.HTTP_405_METHOD_NOT_ALLOWED,
            ],
        )

        self.assertTrue(
            Student.objects.filter(pk=student.pk).exists()
        )


class StudentDataPrivacyAPITests(StudentAPITestBase):

    def test_accountant_receives_limited_student_information(self):
        accountant = self.create_user("accountant-privacy@example.com")

        self.create_membership(
            accountant,
            self.school,
            SchoolMembership.Role.ACCOUNTANT,
        )

        student = self.create_student("PRIVACY001")

        self.authenticate(accountant)

        response = self.client.get(
            self.student_detail_url(student)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        restricted_fields = [
            "date_of_birth",
            "email",
            "phone_number",
            "address",
            "passport",
            "notes",
        ]

        for field in restricted_fields:
            self.assertNotIn(
                field,
                response.data,
                msg=f"Accountant response exposes restricted field: {field}",
            )

    def test_school_admin_can_access_full_student_information(self):
        student = self.create_student("FULLDATA001")

        self.authenticate(self.admin)

        response = self.client.get(
            self.student_detail_url(student)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertIn("date_of_birth", response.data)
        self.assertIn("address", response.data)
        self.assertIn("notes", response.data)

class StudentDashboardAPITests(StudentAPITestBase):

    def test_student_can_retrieve_own_dashboard(self):
        student_user = self.create_user("student@example.com")

        self.create_membership(
            student_user,
            self.school,
            SchoolMembership.Role.STUDENT,
        )

        student = self.create_student(
            admission_number="STU-1234567890",
            user=student_user,
        )

        session = AcademicSession.objects.create(
            school=self.school,
            name="2026/2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 7, 31),
            is_current=True,
        )

        term = AcademicTerm.objects.create(
            session=session,
            name="First Term",
            term_number=1,
            start_date=date(2026, 9, 1),
            end_date=date(2026, 12, 18),
            is_current=True,
        )

        class_level = ClassLevel.objects.create(
            school=self.school,
            name="JSS 1",
            category=ClassLevel.Category.JUNIOR_SECONDARY,
        )

        school_class = SchoolClass.objects.create(
            school=self.school,
            class_level=class_level,
            section_name="A",
        )

        StudentEnrollment.objects.create(
            school=self.school,
            student=student,
            session=session,
            school_class=school_class,
            enrollment_date=date(2026, 9, 10),
            status=StudentEnrollment.Status.ACTIVE,
        )

        self.client.force_authenticate(user=student_user)
        self.client.credentials(
            HTTP_X_SCHOOL_ROLE=SchoolMembership.Role.STUDENT,
        )

        response = self.client.get(
            f"/api/schools/{self.school.id}/students/me/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["student"]["admission_number"],
            "STU-1234567890",
        )
        self.assertEqual(
            response.data["current_session"]["name"],
            "2026/2027",
        )
        self.assertEqual(
            response.data["current_term"]["name"],
            "First Term",
        )
        self.assertEqual(
            response.data["current_enrollment"]["class_name"],
            "JSS 1 A",
        )
        self.assertEqual(
            response.data["current_enrollment"]["class_id"],
            str(school_class.id),
        )

        self.assertEqual(
            response.data["current_enrollment"]["session_id"],
            str(session.id),
        )

    def test_non_student_cannot_access_student_dashboard(self):
        self.client.force_authenticate(user=self.admin)
        self.client.credentials(
            HTTP_X_SCHOOL_ROLE=SchoolMembership.Role.SCHOOL_ADMIN,
        )

        response = self.client.get(
            f"/api/schools/{self.school.id}/students/me/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_student_without_linked_student_record_gets_404(self):
        student_user = self.create_user("unlinked@example.com")

        self.create_membership(
            student_user,
            self.school,
            SchoolMembership.Role.STUDENT,
        )

        self.client.force_authenticate(user=student_user)
        self.client.credentials(
            HTTP_X_SCHOOL_ROLE=SchoolMembership.Role.STUDENT,
        )

        response = self.client.get(
            f"/api/schools/{self.school.id}/students/me/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_non_active_student_cannot_access_dashboard(self):
        student_user = self.create_user("inactive_student@example.com")

        self.create_membership(
            student_user,
            self.school,
            SchoolMembership.Role.STUDENT,
        )

        student = self.create_student(
            admission_number="STU-1234567891",
            user=student_user,
        )

        self.client.force_authenticate(user=student_user)
        self.client.credentials(
            HTTP_X_SCHOOL_ROLE=SchoolMembership.Role.STUDENT,
        )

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
                    f"/api/schools/{self.school.id}/students/me/"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )


class StudentSelfProfileAPITests(StudentAPITestBase):

    @property
    def profile_url(self):
        return f"/api/schools/{self.school.id}/students/me/profile/"

    def create_linked_student(self):
        student_user = self.create_user("student-profile@example.com")

        self.create_membership(
            student_user,
            self.school,
            SchoolMembership.Role.STUDENT,
        )

        student = self.create_student(
            "PROFILE001",
            user=student_user,
            first_name="John",
            last_name="Doe",
        )

        self.authenticate(student_user)

        return student_user, student

    def test_student_can_retrieve_own_profile(self):
        student_user, student = self.create_linked_student()

        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(str(response.data["id"]), str(student.id))
        self.assertEqual(response.data["first_name"], "John")
        self.assertEqual(response.data["email"], student.email)

    def test_student_can_update_permitted_profile_fields(self):
        student_user, student = self.create_linked_student()

        response = self.client.patch(
            self.profile_url,
            {
                "first_name": "Updated",
                "middle_name": "Middle",
                "last_name": "Student",
                "date_of_birth": "2011-06-15",
                "gender": Student.Gender.FEMALE,
                "phone_number": "08098765432",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        student.refresh_from_db()

        self.assertEqual(student.first_name, "Updated")
        self.assertEqual(student.middle_name, "Middle")
        self.assertEqual(student.last_name, "Student")
        self.assertEqual(str(student.date_of_birth), "2011-06-15")
        self.assertEqual(student.gender, Student.Gender.FEMALE)
        self.assertEqual(student.phone_number, "08098765432")

    def test_student_cannot_change_email_or_restricted_fields(self):
        student_user, student = self.create_linked_student()

        original_email = student.email
        original_admission_number = student.admission_number
        original_address = student.address
        original_notes = student.notes

        response = self.client.patch(
            self.profile_url,
            {
                "email": "changed@example.com",
                "admission_number": "CHANGED001",
                "address": "Changed Address",
                "notes": "Changed notes",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        student.refresh_from_db()

        self.assertEqual(student.email, original_email)
        self.assertEqual(student.admission_number, original_admission_number)
        self.assertEqual(student.address, original_address)
        self.assertEqual(student.notes, original_notes)

    def test_non_student_cannot_access_student_profile_endpoint(self):
        self.authenticate(self.admin)

        response = self.client.get(self.profile_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_access_student_profile(self):
        response = self.client.get(self.profile_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )