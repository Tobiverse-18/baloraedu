from django.test import TestCase
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.schools.models import School


class PublicSchoolDetailAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.owner = User.objects.create_user(
            email="owner@publicschool.test",
            password="TestPassword123!",
            first_name="Test",
            last_name="Owner",
        )

        self.school = School.objects.create(
            name="Greenfield Academy",
            email="info@greenfield.test",
            phone_number="08012345678",
            address="Lagos, Nigeria",
            website="https://greenfield.test",
            status=School.Status.ACTIVE,
            accepting_applications=True,
            created_by=self.owner,
        )

        self.url = reverse(
            "public-school-detail",
            kwargs={"slug": self.school.slug},
        )

    def test_active_school_is_publicly_accessible(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["name"],
            "Greenfield Academy",
        )

        self.assertEqual(
            response.data["slug"],
            self.school.slug,
        )

    def test_authentication_is_not_required(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_public_response_contains_expected_information(self):
        response = self.client.get(self.url)

        expected_fields = {
            "id",
            "name",
            "slug",
            "email",
            "phone_number",
            "address",
            "website",
            "logo",
            "status",
            "accepting_applications",
        }

        self.assertEqual(
            set(response.data.keys()),
            expected_fields,
        )

    def test_public_response_does_not_expose_private_information(self):
        response = self.client.get(self.url)

        private_fields = {
            "created_by",
            "timezone",
            "memberships",
            "invitations",
            "membership_applications",
            "permissions",
        }

        for field in private_fields:
            self.assertNotIn(field, response.data)

    def test_pending_school_is_not_publicly_accessible(self):
        self.school.status = School.Status.PENDING
        self.school.save(update_fields=["status"])

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_suspended_school_is_not_publicly_accessible(self):
        self.school.status = School.Status.SUSPENDED
        self.school.save(update_fields=["status"])

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_archived_school_is_not_publicly_accessible(self):
        self.school.status = School.Status.ARCHIVED
        self.school.save(update_fields=["status"])

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_application_availability_is_returned(self):
        self.school.accepting_applications = True
        self.school.save(update_fields=["accepting_applications"])

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(
            response.data["accepting_applications"]
        )

    def test_closed_applications_are_reported_correctly(self):
        self.school.accepting_applications = False
        self.school.save(update_fields=["accepting_applications"])

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(
            response.data["accepting_applications"]
        )

    def test_unknown_school_slug_returns_404(self):
        url = reverse(
            "public-school-detail",
            kwargs={"slug": "school-that-does-not-exist"},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )