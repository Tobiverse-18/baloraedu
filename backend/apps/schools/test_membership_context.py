
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from rest_framework.exceptions import NotFound, PermissionDenied

from .membership_context import (
    SchoolRoleSelectionRequired,
    resolve_school_membership,
)
from .models import School, SchoolMembership
from apps.staff.models import StaffProfile


User = get_user_model()


class SchoolMembershipResolverTests(TestCase):

    def setUp(self):
        self.factory = RequestFactory()

        self.user = User.objects.create_user(
            email="teacher@example.com",
            password="TestPassword123!",
            first_name="Test",
            last_name="Teacher",
        )

        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="TestPassword123!",
            first_name="Other",
            last_name="User",
        )

        self.school = School.objects.create(
            name="Test School",
            slug="test-school",
            status=School.Status.ACTIVE,
        )

        self.membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.user,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.staff_profile = StaffProfile.objects.create(
            school=self.school,
            user=self.user,
            staff_number="STAFF-001",
            first_name="Test",
            last_name="Teacher",
            job_title="Teacher",
            staff_type=StaffProfile.StaffType.TEACHING,
            status=StaffProfile.Status.ACTIVE,
        )

    def make_request(self, user=None, role=None):
        request = self.factory.get("/")

        request.user = user or self.user

        if role is not None:
            request.META["HTTP_X_SCHOOL_ROLE"] = role

        return request

    def create_parent_membership(self, status=None):
        return SchoolMembership.objects.create(
            school=self.school,
            user=self.user,
            role=SchoolMembership.Role.PARENT,
            status=status or SchoolMembership.Status.ACTIVE,
        )

    def test_single_membership_is_selected_automatically(self):
        request = self.make_request()

        membership = resolve_school_membership(
            request,
            self.school.id,
        )

        self.assertEqual(membership, self.membership)
        self.assertEqual(request.school, self.school)
        self.assertEqual(request.school_membership, self.membership)

    def test_matching_role_header_selects_membership(self):
        request = self.make_request(
            role=SchoolMembership.Role.TEACHER,
        )

        membership = resolve_school_membership(
            request,
            self.school.id,
        )

        self.assertEqual(membership, self.membership)

    def test_multiple_active_roles_require_explicit_selection(self):
        self.create_parent_membership()

        request = self.make_request()

        with self.assertRaises(SchoolRoleSelectionRequired) as context:
            resolve_school_membership(
                request,
                self.school.id,
            )

        self.assertEqual(context.exception.status_code, 409)

    def test_teacher_role_is_selected_when_multiple_roles_exist(self):
        self.create_parent_membership()

        request = self.make_request(
            role=SchoolMembership.Role.TEACHER,
        )

        membership = resolve_school_membership(
            request,
            self.school.id,
        )

        self.assertEqual(membership, self.membership)
        self.assertEqual(
            request.school_membership.role,
            SchoolMembership.Role.TEACHER,
        )

    def test_parent_role_is_selected_when_multiple_roles_exist(self):
        parent_membership = self.create_parent_membership()

        request = self.make_request(
            role=SchoolMembership.Role.PARENT,
        )

        membership = resolve_school_membership(
            request,
            self.school.id,
        )

        self.assertEqual(membership, parent_membership)
        self.assertEqual(
            request.school_membership.role,
            SchoolMembership.Role.PARENT,
        )

    def test_inactive_role_cannot_be_selected(self):
        self.create_parent_membership(
            status=SchoolMembership.Status.SUSPENDED,
        )

        request = self.make_request(
            role=SchoolMembership.Role.PARENT,
        )

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_invalid_role_header_is_rejected(self):
        request = self.make_request(role="invalid_role")

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_role_belonging_to_another_user_is_rejected(self):
        SchoolMembership.objects.create(
            school=self.school,
            user=self.other_user,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

        request = self.make_request(
            role=SchoolMembership.Role.SCHOOL_OWNER,
        )

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_role_header_is_case_sensitive(self):
        request = self.make_request(role="TEACHER")

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_user_without_membership_is_rejected(self):
        request = self.make_request(user=self.other_user)

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_revoked_membership_is_rejected(self):
        self.membership.status = SchoolMembership.Status.REVOKED
        self.membership.save(update_fields=["status"])

        request = self.make_request()

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_suspended_membership_is_rejected(self):
        self.membership.status = SchoolMembership.Status.SUSPENDED
        self.membership.save(update_fields=["status"])

        request = self.make_request()

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_suspended_school_is_rejected(self):
        self.school.status = School.Status.SUSPENDED
        self.school.save(update_fields=["status"])

        request = self.make_request()

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_archived_school_is_rejected(self):
        self.school.status = School.Status.ARCHIVED
        self.school.save(update_fields=["status"])

        request = self.make_request()

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_pending_school_membership_can_be_resolved(self):
        self.school.status = School.Status.PENDING
        self.school.save(update_fields=["status"])

        request = self.make_request()

        membership = resolve_school_membership(
            request,
            self.school.id,
        )

        self.assertEqual(membership, self.membership)
        self.assertEqual(request.school.status, School.Status.PENDING)

    def test_nonexistent_school_returns_not_found(self):
        request = self.make_request()

        with self.assertRaises(NotFound):
            resolve_school_membership(
                request,
                "00000000-0000-0000-0000-000000000000",
            )

    def test_unauthenticated_user_is_rejected(self):
        request = self.make_request(
            user=SimpleNamespace(is_authenticated=False),
        )

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_employee_membership_requires_staff_profile(self):
        self.staff_profile.delete()

        request = self.make_request()

        with self.assertRaises(PermissionDenied):
            resolve_school_membership(
                request,
                self.school.id,
            )

    def test_inactive_staff_profiles_cannot_access_employee_membership(self):
        inactive_statuses = (
            StaffProfile.Status.ON_LEAVE,
            StaffProfile.Status.SUSPENDED,
            StaffProfile.Status.TERMINATED,
        )

        for staff_status in inactive_statuses:
            with self.subTest(status=staff_status):
                self.staff_profile.status = staff_status
                self.staff_profile.save(update_fields=["status"])

                request = self.make_request()

                with self.assertRaises(PermissionDenied):
                    resolve_school_membership(
                        request,
                        self.school.id,
                    )

        # Restore the fixture for any subsequent test operations.
        self.staff_profile.status = StaffProfile.Status.ACTIVE
        self.staff_profile.save(update_fields=["status"])

    def test_active_staff_profile_allows_employee_membership(self):
        request = self.make_request()

        membership = resolve_school_membership(
            request,
            self.school.id,
        )

        self.assertEqual(membership, self.membership)

    def test_inactive_employee_profile_does_not_block_parent_role(self):
        parent_membership = self.create_parent_membership()

        self.staff_profile.status = StaffProfile.Status.TERMINATED
        self.staff_profile.save(update_fields=["status"])

        request = self.make_request(
            role=SchoolMembership.Role.PARENT,
        )

        membership = resolve_school_membership(
            request,
            self.school.id,
        )

        self.assertEqual(membership, parent_membership)
