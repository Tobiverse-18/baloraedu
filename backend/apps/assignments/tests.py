from datetime import date

from io import BytesIO
from PIL import Image

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import (
    AcademicSession,
    ClassLevel,
    SchoolClass,
)
from apps.assignments.models import Assignment
from apps.schools.models import School, SchoolMembership
from apps.students.models import Student, StudentEnrollment


User = get_user_model()


class AssignmentAPITestBase(APITestCase):

    def setUp(self):
        self.school = School.objects.create(
            name="Assignment Test School",
            status=School.Status.ACTIVE,
        )

        self.other_school = School.objects.create(
            name="Another Assignment Test School",
            status=School.Status.ACTIVE,
        )

        self.admin = self.create_user("admin@example.com")

        SchoolMembership.objects.create(
            school=self.school,
            user=self.admin,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.base_url = (
            f"/api/schools/{self.school.id}/assignments/"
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

        self.class_a = SchoolClass.objects.create(
            school=self.school,
            class_level=self.class_level,
            section_name="A",
        )

        self.class_b = SchoolClass.objects.create(
            school=self.school,
            class_level=self.class_level,
            section_name="B",
        )

        self.other_level = ClassLevel.objects.create(
            school=self.school,
            name="JSS 2",
            category=ClassLevel.Category.JUNIOR_SECONDARY,
        )

        self.other_class = SchoolClass.objects.create(
            school=self.school,
            class_level=self.other_level,
            section_name="A",
        )

    def create_user(self, email):
        return User.objects.create_user(
            email=email,
            password="TestPassword123!",
            first_name="Test",
            last_name="User",
        )

    def create_student(self, email, admission_number, school_class):
        user = self.create_user(email)

        SchoolMembership.objects.create(
            school=self.school,
            user=user,
            role=SchoolMembership.Role.STUDENT,
            status=SchoolMembership.Status.ACTIVE,
        )

        student = Student.objects.create(
            school=self.school,
            user=user,
            admission_number=admission_number,
            first_name="Test",
            last_name="Student",
            date_of_birth="2012-05-10",
            gender=Student.Gender.MALE,
            email=email,
            phone_number="08012345678",
            address="Test Street",
            admission_date="2026-09-01",
        )

        StudentEnrollment.objects.create(
            school=self.school,
            student=student,
            session=self.session,
            school_class=school_class,
            enrollment_date=date(2026, 9, 10),
            status=StudentEnrollment.Status.ACTIVE,
        )

        return user, student

    def create_assignment_image(self):
        image_buffer = BytesIO()

        image = Image.new(
            "RGB",
            (100, 100),
            color="white",
        )

        image.save(image_buffer, format="PNG")
        image_buffer.seek(0)

        return SimpleUploadedFile(
            "assignment.png",
            image_buffer.read(),
            content_type="image/png",
        )

    def authenticate(self, user, role=None):
        self.client.force_authenticate(user=user)

        if role:
            self.client.credentials(
                HTTP_X_SCHOOL_ROLE=role,
            )


class AssignmentStaffAPITests(AssignmentAPITestBase):

    def test_school_admin_can_list_assignments(self):
        self.authenticate(self.admin)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_school_admin_can_create_assignment(self):
        self.authenticate(self.admin)

        response = self.client.post(
            self.base_url,
            {
                "class_level": str(self.class_level.id),
                "image": self.create_assignment_image(),
            },
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            Assignment.objects.filter(
                school=self.school,
                class_level=self.class_level,
            ).count(),
            1,
        )

    def test_assignment_is_saved_with_correct_school_and_creator(self):
        self.authenticate(self.admin)

        response = self.client.post(
            self.base_url,
            {
                "class_level": str(self.class_level.id),
                "image": self.create_assignment_image(),
            },
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        assignment = Assignment.objects.get()

        self.assertEqual(assignment.school, self.school)
        self.assertEqual(assignment.created_by, self.admin)
        self.assertEqual(assignment.class_level, self.class_level)

    def test_assignment_cannot_target_another_schools_class_level(self):
        foreign_level = ClassLevel.objects.create(
            school=self.other_school,
            name="Primary 1",
            category=ClassLevel.Category.PRIMARY,
        )

        self.authenticate(self.admin)

        response = self.client.post(
            self.base_url,
            {
                "class_level": str(foreign_level.id),
                "image": self.create_assignment_image(),
            },
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(Assignment.objects.count(), 0)

    def test_student_cannot_access_staff_assignment_endpoint(self):
        student_user, student = self.create_student(
            "student@example.com",
            "STU-0000000001",
            self.class_a,
        )

        self.authenticate(
            student_user,
            SchoolMembership.Role.STUDENT,
        )

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_parent_cannot_access_staff_assignment_endpoint(self):
        parent = self.create_user("parent@example.com")

        SchoolMembership.objects.create(
            school=self.school,
            user=parent,
            role=SchoolMembership.Role.PARENT,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.authenticate(
            parent,
            SchoolMembership.Role.PARENT,
        )

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_list_assignments(self):
        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_assignment_list_is_isolated_to_requested_school(self):
        Assignment.objects.create(
            school=self.school,
            class_level=self.class_level,
            image=self.create_assignment_image(),
            created_by=self.admin,
        )

        other_admin = self.create_user("otheradmin@example.com")

        other_membership = SchoolMembership.objects.create(
            school=self.other_school,
            user=other_admin,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
            status=SchoolMembership.Status.ACTIVE,
        )

        foreign_level = ClassLevel.objects.create(
            school=self.other_school,
            name="Primary 1",
            category=ClassLevel.Category.PRIMARY,
        )

        Assignment.objects.create(
            school=self.other_school,
            class_level=foreign_level,
            image=self.create_assignment_image(),
            created_by=other_admin,
        )

        self.authenticate(self.admin)

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)


class StudentAssignmentAPITests(AssignmentAPITestBase):

    def setUp(self):
        super().setUp()

        self.student_user, self.student = self.create_student(
            "student@example.com",
            "STU-0000000001",
            self.class_b,
        )

        self.other_student_user, self.other_student = self.create_student(
            "otherstudent@example.com",
            "STU-0000000002",
            self.other_class,
        )

        self.student_url = (
            f"/api/schools/{self.school.id}/assignments/my/"
        )

    def create_saved_assignment(self, class_level):
        return Assignment.objects.create(
            school=self.school,
            class_level=class_level,
            image=self.create_assignment_image(),
            created_by=self.admin,
        )

    def test_student_can_view_assignments_for_own_class_level(self):
        assignment = self.create_saved_assignment(
            self.class_level,
        )

        self.authenticate(
            self.student_user,
            SchoolMembership.Role.STUDENT,
        )

        response = self.client.get(self.student_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        assignment_ids = [
            str(item["id"])
            for item in response.data
        ]

        self.assertIn(str(assignment.id), assignment_ids)

    def test_assignment_for_class_level_is_visible_across_sections(self):
        assignment = self.create_saved_assignment(
            self.class_level,
        )

        # The student is enrolled in JSS 1B.
        # The assignment targets JSS 1 as a whole.
        self.assertEqual(
            self.student.enrollments.first().school_class,
            self.class_b,
        )

        self.authenticate(
            self.student_user,
            SchoolMembership.Role.STUDENT,
        )

        response = self.client.get(self.student_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        assignment_ids = [
            str(item["id"])
            for item in response.data
        ]

        self.assertIn(str(assignment.id), assignment_ids)

    def test_student_cannot_see_assignments_for_another_class_level(self):
        own_assignment = self.create_saved_assignment(
            self.class_level,
        )

        other_assignment = self.create_saved_assignment(
            self.other_level,
        )

        self.authenticate(
            self.student_user,
            SchoolMembership.Role.STUDENT,
        )

        response = self.client.get(self.student_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        assignment_ids = [
            str(item["id"])
            for item in response.data
        ]

        self.assertIn(str(own_assignment.id), assignment_ids)
        self.assertNotIn(str(other_assignment.id), assignment_ids)

    def test_student_without_current_enrollment_gets_empty_list(self):
        self.student.enrollments.all().delete()

        self.authenticate(
            self.student_user,
            SchoolMembership.Role.STUDENT,
        )

        response = self.client.get(self.student_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data, [])

    def test_non_student_cannot_access_student_assignments(self):
        self.authenticate(self.admin)

        response = self.client.get(self.student_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_student_cannot_access_another_schools_assignments(self):
        foreign_school_user = self.create_user(
            "foreignstudent@example.com",
        )

        SchoolMembership.objects.create(
            school=self.other_school,
            user=foreign_school_user,
            role=SchoolMembership.Role.STUDENT,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.authenticate(
            foreign_school_user,
            SchoolMembership.Role.STUDENT,
        )

        response = self.client.get(self.student_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )