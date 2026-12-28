
from django.test import TestCase
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.schools.models import (
    School,
    SchoolMembership,
    SchoolMemberPermission,
)
from apps.staff.models import StaffProfile


class MySchoolPermissionsAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.owner = User.objects.create_user(
            email="mypermissionsowner@test.com",
            password="TestPassword123!",
            first_name="Permission",
            last_name="Owner",
        )

        self.teacher = User.objects.create_user(
            email="mypermissionsteacher@test.com",
            password="TestPassword123!",
            first_name="Permission",
            last_name="Teacher",
        )

        self.school = School.objects.create(
            name="My Permissions Test School",
            status=School.Status.ACTIVE,
            created_by=self.owner,
        )

        self.teacher_membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.teacher,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.teacher_staff_profile = StaffProfile.objects.create(
            school=self.school,
            user=self.teacher,
            staff_number="STAFF-002",
            first_name="Permission",
            last_name="Teacher",
            job_title="Teacher",
            staff_type=StaffProfile.StaffType.TEACHING,
            status=StaffProfile.Status.ACTIVE,
        )

        self.url = reverse(
            "my_school_permissions",
            kwargs={
                "school_id": self.school.id,
            },
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def get_permissions(self, response):
        return {
            item["permission"]: item
            for item in response.data["permissions"]
        }

    def create_parent_membership(self):
        return SchoolMembership.objects.create(
            school=self.school,
            user=self.teacher,
            role=SchoolMembership.Role.PARENT,
            status=SchoolMembership.Status.ACTIVE,
        )

    def test_teacher_can_view_own_effective_permissions(self):
        self.authenticate(self.teacher)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["membership_id"],
            str(self.teacher_membership.id),
        )
        self.assertEqual(
            response.data["role"],
            SchoolMembership.Role.TEACHER,
        )

        permissions = self.get_permissions(response)

        self.assertTrue(
            permissions["calendar.view"]["effective_access"]
        )
        self.assertFalse(
            permissions["calendar.manage"]["effective_access"]
        )

    def test_custom_permission_grant_is_reflected(self):
        self.authenticate(self.teacher)

        SchoolMemberPermission.objects.create(
            membership=self.teacher_membership,
            permission="calendar.manage",
            is_granted=True,
            assigned_by=self.owner,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        permissions = self.get_permissions(response)

        self.assertTrue(
            permissions["calendar.manage"]["effective_access"]
        )
        self.assertTrue(
            permissions["calendar.manage"]["custom_override"]
        )

    def test_custom_permission_denial_is_reflected(self):
        self.authenticate(self.teacher)

        SchoolMemberPermission.objects.create(
            membership=self.teacher_membership,
            permission="calendar.view",
            is_granted=False,
            assigned_by=self.owner,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        permissions = self.get_permissions(response)

        self.assertFalse(
            permissions["calendar.view"]["effective_access"]
        )
        self.assertFalse(
            permissions["calendar.view"]["custom_override"]
        )

    def test_teacher_permission_grant_does_not_leak_to_parent(self):
        parent_membership = self.create_parent_membership()

        SchoolMemberPermission.objects.create(
            membership=self.teacher_membership,
            permission="calendar.manage",
            is_granted=True,
            assigned_by=self.owner,
        )

        self.authenticate(self.teacher)

        response = self.client.get(
            self.url,
            HTTP_X_SCHOOL_ROLE=SchoolMembership.Role.PARENT,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["membership_id"],
            str(parent_membership.id),
        )
        self.assertEqual(
            response.data["role"],
            SchoolMembership.Role.PARENT,
        )

        permissions = self.get_permissions(response)

        self.assertFalse(
            permissions["calendar.manage"]["effective_access"]
        )
        self.assertFalse(
            permissions["calendar.manage"]["custom_override"]
        )

    def test_parent_permission_grant_does_not_leak_to_teacher(self):
        parent_membership = self.create_parent_membership()

        SchoolMemberPermission.objects.create(
            membership=parent_membership,
            permission="calendar.manage",
            is_granted=True,
            assigned_by=self.owner,
        )

        self.authenticate(self.teacher)

        response = self.client.get(
            self.url,
            HTTP_X_SCHOOL_ROLE=SchoolMembership.Role.TEACHER,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["membership_id"],
            str(self.teacher_membership.id),
        )
        self.assertEqual(
            response.data["role"],
            SchoolMembership.Role.TEACHER,
        )

        permissions = self.get_permissions(response)

        self.assertFalse(
            permissions["calendar.manage"]["effective_access"]
        )
        self.assertFalse(
            permissions["calendar.manage"]["custom_override"]
        )

    def test_inactive_membership_cannot_view_permissions(self):
        self.authenticate(self.teacher)

        self.teacher_membership.status = (
            SchoolMembership.Status.SUSPENDED
        )
        self.teacher_membership.save()

        response = self.client.get(self.url)

        self.assertIn(
            response.status_code,
            [
                status.HTTP_403_FORBIDDEN,
                status.HTTP_404_NOT_FOUND,
            ],
        )

    def test_user_cannot_view_another_schools_permissions(self):
        self.authenticate(self.teacher)

        another_school = School.objects.create(
            name="Another Permissions School",
            status=School.Status.ACTIVE,
            created_by=self.owner,
        )

        another_school_url = reverse(
            "my_school_permissions",
            kwargs={
                "school_id": another_school.id,
            },
        )

        response = self.client.get(another_school_url)

        self.assertIn(
            response.status_code,
            [
                status.HTTP_403_FORBIDDEN,
                status.HTTP_404_NOT_FOUND,
            ],
        )

    def test_unauthenticated_user_cannot_view_permissions(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
