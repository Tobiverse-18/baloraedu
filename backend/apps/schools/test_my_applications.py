from django.test import TestCase
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.schools.models import (
    School,
    SchoolMembershipApplication,
)


class MySchoolMembershipApplicationAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.applicant = self.create_user(
            "applicant@myapplications.test"
        )
        self.other_applicant = self.create_user(
            "other@myapplications.test"
        )

        self.school_one = self.create_school(
            "First Application School"
        )
        self.school_two = self.create_school(
            "Second Application School"
        )

        self.url = reverse(
            "my-school-membership-applications"
        )

    def create_user(self, email):
        return User.objects.create_user(
            email=email,
            password="TestPassword123!",
            first_name="Test",
            last_name="Applicant",
        )

    def create_school(self, name):
        return School.objects.create(
            name=name,
            status=School.Status.ACTIVE,
            created_by=self.applicant,
        )

    def create_application(
        self,
        applicant,
        school,
        role=SchoolMembershipApplication.RequestedRole.TEACHER,
        application_status=SchoolMembershipApplication.Status.PENDING,
        review_note="",
    ):
        return SchoolMembershipApplication.objects.create(
            applicant=applicant,
            school=school,
            requested_role=role,
            status=application_status,
            review_note=review_note,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    # --------------------------------------------------
    # Authentication
    # --------------------------------------------------

    def test_unauthenticated_user_cannot_list_applications(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # --------------------------------------------------
    # Application listing
    # --------------------------------------------------

    def test_applicant_can_list_own_applications(self):
        self.create_application(
            self.applicant,
            self.school_one,
        )

        self.authenticate(self.applicant)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(len(response.data), 1)

    def test_applicant_can_see_applications_from_multiple_schools(self):
        self.create_application(
            self.applicant,
            self.school_one,
        )
        self.create_application(
            self.applicant,
            self.school_two,
            role=SchoolMembershipApplication.RequestedRole.STUDENT,
        )

        self.authenticate(self.applicant)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(len(response.data), 2)

        returned_school_names = {
            application["school_name"]
            for application in response.data
        }

        self.assertSetEqual(
            returned_school_names,
            {
                self.school_one.name,
                self.school_two.name,
            },
        )

    def test_applicant_cannot_see_another_users_applications(self):
        self.create_application(
            self.applicant,
            self.school_one,
        )
        self.create_application(
            self.other_applicant,
            self.school_two,
        )

        self.authenticate(self.applicant)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]["school_name"],
            self.school_one.name,
        )

    def test_applicant_with_no_applications_gets_empty_list(self):
        self.authenticate(self.applicant)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(response.data, [])

    # --------------------------------------------------
    # Returned application details
    # --------------------------------------------------

    def test_application_response_contains_expected_fields(self):
        application = self.create_application(
            self.applicant,
            self.school_one,
            role=SchoolMembershipApplication.RequestedRole.TEACHER,
        )

        self.authenticate(self.applicant)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        result = response.data[0]

        expected_fields = {
            "id",
            "school",
            "school_name",
            "school_slug",
            "requested_role",
            "status",
            "review_note",
            "reviewed_at",
            "created_at",
            "updated_at",
        }

        self.assertSetEqual(
            set(result.keys()),
            expected_fields,
        )

        self.assertEqual(
            result["id"],
            str(application.id),
        )
        self.assertEqual(
            result["school_name"],
            self.school_one.name,
        )
        self.assertEqual(
            result["requested_role"],
            SchoolMembershipApplication.RequestedRole.TEACHER,
        )
        self.assertEqual(
            result["status"],
            SchoolMembershipApplication.Status.PENDING,
        )

    def test_application_status_is_returned_correctly(self):
        self.create_application(
            self.applicant,
            self.school_one,
            application_status=(
                SchoolMembershipApplication.Status.APPROVED
            ),
            review_note="Approved by school management.",
        )

        self.authenticate(self.applicant)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        result = response.data[0]

        self.assertEqual(
            result["status"],
            SchoolMembershipApplication.Status.APPROVED,
        )
        self.assertEqual(
            result["review_note"],
            "Approved by school management.",
        )

    def test_applications_are_ordered_newest_first(self):
        older = self.create_application(
            self.applicant,
            self.school_one,
        )

        newer = self.create_application(
            self.applicant,
            self.school_two,
            role=SchoolMembershipApplication.RequestedRole.STUDENT,
        )

        # Ensure deterministic ordering.
        from django.utils import timezone
        from datetime import timedelta

        older.created_at = timezone.now() - timedelta(days=2)
        older.save(update_fields=["created_at"])

        newer.created_at = timezone.now()
        newer.save(update_fields=["created_at"])

        self.authenticate(self.applicant)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data[0]["id"],
            str(newer.id),
        )
        self.assertEqual(
            response.data[1]["id"],
            str(older.id),
        )