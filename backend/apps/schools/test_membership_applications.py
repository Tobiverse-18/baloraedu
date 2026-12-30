import hashlib
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APIClient

from apps.staff.models import StaffProfile
from apps.students.models import Student
from unittest.mock import patch

from apps.accounts.models import User
from apps.schools.models import (
    School,
    SchoolMembership,
    SchoolInvitation,
    SchoolMembershipApplication,
)


class SchoolMembershipApplicationAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.owner = self.create_user("owner@applications.test")

        self.school = School.objects.create(
            name="Application Test School",
            status=School.Status.ACTIVE,
            created_by=self.owner,
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=self.owner,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.apply_url = reverse(
            "school_membership_applications",
            kwargs={"school_id": self.school.id},
        )

        self.manage_url = reverse(
            "school_membership_applications_manage",
            kwargs={"school_id": self.school.id},
        )

    def create_user(self, email, is_active=True):
        return User.objects.create_user(
            email=email,
            password="TestPassword123!",
            first_name="Test",
            last_name="User",
            is_active=is_active,
        )

    def authenticate(self, user, role=None):
        self.client.force_authenticate(user=user)

        if role:
            self.client.credentials(
                HTTP_X_SCHOOL_ROLE=role,
            )

    def create_application(
        self,
        applicant=None,
        role=SchoolMembershipApplication.RequestedRole.TEACHER,
        application_status=SchoolMembershipApplication.Status.PENDING,
    ):
        if applicant is None:
            applicant = self.create_user(
                "applicant@applications.test"
            )

        return SchoolMembershipApplication.objects.create(
            school=self.school,
            applicant=applicant,
            requested_role=role,
            status=application_status,
        )

    def create_admin(self):
        admin = self.create_user("admin@applications.test")

        SchoolMembership.objects.create(
            school=self.school,
            user=admin,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
            status=SchoolMembership.Status.ACTIVE,
        )

        return admin

    # --------------------------------------------------
    # Application submission
    # --------------------------------------------------

    def test_authenticated_user_can_apply(self):
        applicant = self.create_user("teacher@applications.test")
        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {
                "requested_role": (
                    SchoolMembershipApplication.RequestedRole.TEACHER
                ),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        application = SchoolMembershipApplication.objects.get(
            school=self.school,
            applicant=applicant,
        )

        self.assertEqual(
            application.requested_role,
            SchoolMembershipApplication.RequestedRole.TEACHER,
        )

        self.assertEqual(
            application.status,
            SchoolMembershipApplication.Status.PENDING,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

    def test_application_is_created_with_pending_status(self):
        applicant = self.create_user("pending@applications.test")
        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "student"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            response.data["application"]["status"],
            SchoolMembershipApplication.Status.PENDING,
        )

    def test_unauthenticated_user_cannot_apply(self):
        response = self.client.post(
            self.apply_url,
            {"requested_role": "teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_inactive_user_cannot_apply(self):
        applicant = self.create_user(
            "inactive@applications.test",
            is_active=False,
        )

        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_user_cannot_apply_for_school_owner_role(self):
        applicant = self.create_user("ownerrequest@applications.test")
        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "school_owner"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_user_cannot_apply_for_school_admin_role(self):
        applicant = self.create_user("adminrequest@applications.test")
        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "school_admin"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invalid_role_is_rejected(self):
        applicant = self.create_user("invalidrole@applications.test")
        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "super_admin"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_duplicate_pending_application_is_rejected(self):
        applicant = self.create_user("duplicate@applications.test")

        self.create_application(applicant=applicant)

        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            SchoolMembershipApplication.objects.filter(
                school=self.school,
                applicant=applicant,
                requested_role="teacher",
                status=SchoolMembershipApplication.Status.PENDING,
            ).count(),
            1,
        )

    def test_user_cannot_apply_with_existing_active_membership(self):
        applicant = self.create_user("existing@applications.test")

        SchoolMembership.objects.create(
            school=self.school,
            user=applicant,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_user_cannot_apply_with_suspended_membership(self):
        applicant = self.create_user("suspended@applications.test")

        SchoolMembership.objects.create(
            school=self.school,
            user=applicant,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.SUSPENDED,
        )

        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_user_cannot_apply_with_revoked_membership(self):
        applicant = self.create_user("revoked@applications.test")

        SchoolMembership.objects.create(
            school=self.school,
            user=applicant,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.REVOKED,
        )

        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_user_cannot_apply_when_invitation_exists(self):
        applicant = self.create_user("invited@applications.test")

        SchoolInvitation.objects.create(
            school=self.school,
            email=applicant.email,
            role=SchoolMembership.Role.TEACHER,
            token_hash=hashlib.sha256(
                b"application-test-token"
            ).hexdigest(),
            invited_by=self.owner,
            expires_at=timezone.now() + timedelta(days=7),
        )

        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_user_cannot_apply_to_inactive_school(self):
        applicant = self.create_user("inactive.school@applications.test")

        self.school.status = School.Status.SUSPENDED
        self.school.save(update_fields=["status"])

        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_cannot_apply_when_school_closes_applications(self):
        applicant = self.create_user(
            "closed.applications@applications.test"
        )

        self.school.accepting_applications = False
        self.school.save(
            update_fields=["accepting_applications"]
        )

        self.authenticate(applicant)

        response = self.client.post(
            self.apply_url,
            {"requested_role": "teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertFalse(
            SchoolMembershipApplication.objects.filter(
                school=self.school,
                applicant=applicant,
            ).exists()
        )

    # --------------------------------------------------
    # Application management permissions
    # --------------------------------------------------

    def test_school_owner_can_list_applications(self):
        self.create_application()

        self.authenticate(self.owner)

        response = self.client.get(self.manage_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)

    def test_school_admin_can_list_applications(self):
        admin = self.create_admin()
        self.create_application()

        self.authenticate(admin)

        response = self.client.get(self.manage_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_teacher_cannot_list_applications(self):
        teacher = self.create_user("teacher.manager@applications.test")

        SchoolMembership.objects.create(
            school=self.school,
            user=teacher,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.create_application()
        self.authenticate(teacher)

        response = self.client.get(self.manage_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_manage_applications(self):
        response = self.client.get(self.manage_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # --------------------------------------------------
    # Application approval
    # --------------------------------------------------

    def test_owner_can_approve_application(self):
        applicant = self.create_user("approve@applications.test")
        application = self.create_application(applicant=applicant)

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
                "review_note": "Application approved.",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        application.refresh_from_db()

        self.assertEqual(
            application.status,
            SchoolMembershipApplication.Status.APPROVED,
        )

        self.assertEqual(
            application.reviewed_by,
            self.owner,
        )

        self.assertIsNotNone(application.reviewed_at)

        membership = SchoolMembership.objects.get(
            school=self.school,
            user=applicant,
            role=SchoolMembership.Role.TEACHER,
        )

        self.assertEqual(
            membership.status,
            SchoolMembership.Status.ACTIVE,
        )

        staff_profile = StaffProfile.objects.get(
            school=self.school,
            user=applicant,
        )

        self.assertEqual(
            staff_profile.staff_type,
            StaffProfile.StaffType.TEACHING,
        )

        self.assertEqual(staff_profile.job_title, "")
        self.assertEqual(staff_profile.first_name, applicant.first_name)
        self.assertEqual(staff_profile.last_name, applicant.last_name)

        self.assertTrue(staff_profile.staff_number.startswith("STF-"))

        self.assertEqual(
            response.data["staff_profile"]["id"],
            str(staff_profile.id),
        )

    def test_student_approval_creates_student_profile(self):
        applicant = self.create_user("student@applications.test")
        application = self.create_application(
            applicant=applicant,
            role=SchoolMembershipApplication.RequestedRole.STUDENT,
        )

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        membership = SchoolMembership.objects.get(
            school=self.school,
            user=applicant,
            role=SchoolMembership.Role.STUDENT,
        )

        self.assertEqual(
            membership.status,
            SchoolMembership.Status.ACTIVE,
        )

        student = Student.objects.get(
            school=self.school,
            user=applicant,
        )

        self.assertEqual(student.first_name, applicant.first_name)
        self.assertEqual(student.last_name, applicant.last_name)
        self.assertEqual(student.email, applicant.email)
        self.assertTrue(
            student.admission_number.startswith("STU-")
        )
        self.assertEqual(len(student.admission_number), 14)

        self.assertEqual(
            Student.objects.filter(
                school=self.school,
                user=applicant,
            ).count(),
            1,
        )

        self.assertFalse(
            StaffProfile.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

        self.assertEqual(
            response.data["student_profile"]["id"],
            str(student.id),
        )
        self.assertEqual(
            response.data["student_profile"]["admission_number"],
            student.admission_number,
        )
        self.assertIsNone(response.data["staff_profile"])

        self.client.force_authenticate(user=None)

    def test_parent_approval_does_not_create_student_or_staff_profile(self):
        applicant = self.create_user("parent@applications.test")
        application = self.create_application(
            applicant=applicant,
            role=SchoolMembershipApplication.RequestedRole.PARENT,
        )

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Student.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

        self.assertFalse(
            StaffProfile.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

        self.assertIsNone(response.data["student_profile"])
        self.assertIsNone(response.data["staff_profile"])

        self.client.force_authenticate(user=None)

    def test_admin_can_approve_application(self):
        admin = self.create_admin()
        applicant = self.create_user("admin.approve@applications.test")
        application = self.create_application(applicant=applicant)

        self.authenticate(admin)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=applicant,
                role=SchoolMembership.Role.TEACHER,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()
        )

    def test_staff_profile_creation_failure_rolls_back_approval(self):
        applicant = self.create_user(
            "profile.failure@applications.test"
        )
        application = self.create_application(applicant=applicant)

        self.authenticate(self.owner)

        with patch(
            "apps.staff.models.StaffProfile.objects.create",
            side_effect=RuntimeError("Simulated profile creation failure"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    self.manage_url,
                    {
                        "application_id": str(application.id),
                        "decision": "approve",
                    },
                    format="json",
                )

        application.refresh_from_db()

        self.assertEqual(
            application.status,
            SchoolMembershipApplication.Status.PENDING,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=applicant,
                role=SchoolMembership.Role.TEACHER,
            ).exists()
        )

        self.assertFalse(
            StaffProfile.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

    def test_employee_approval_requires_first_and_last_name(self):
        applicant = self.create_user(
            "missing.name@applications.test"
        )

        applicant.first_name = ""
        applicant.last_name = ""
        applicant.save(update_fields=["first_name", "last_name"])

        application = self.create_application(applicant=applicant)

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        application.refresh_from_db()

        self.assertEqual(
            application.status,
            SchoolMembershipApplication.Status.PENDING,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=applicant,
                role=SchoolMembership.Role.TEACHER,
            ).exists()
        )

        self.assertFalse(
            StaffProfile.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

    def test_approval_records_review_note(self):
        applicant = self.create_user("note@applications.test")
        application = self.create_application(applicant=applicant)

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
                "review_note": "  Documents verified.  ",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        application.refresh_from_db()

        self.assertEqual(
            application.review_note,
            "Documents verified.",
        )

    def test_approval_rejects_existing_membership(self):
        applicant = self.create_user("existing.approval@applications.test")

        application = self.create_application(applicant=applicant)

        SchoolMembership.objects.create(
            school=self.school,
            user=applicant,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.REVOKED,
        )

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

        application.refresh_from_db()

        self.assertEqual(
            application.status,
            SchoolMembershipApplication.Status.PENDING,
        )

    def test_approval_rejects_pending_invitation(self):
        applicant = self.create_user("pending.invite@applications.test")
        application = self.create_application(applicant=applicant)

        SchoolInvitation.objects.create(
            school=self.school,
            email=applicant.email,
            role=SchoolMembership.Role.TEACHER,
            token_hash=hashlib.sha256(
                b"pending-application-invitation"
            ).hexdigest(),
            invited_by=self.owner,
            expires_at=timezone.now() + timedelta(days=7),
        )

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

    def test_inactive_applicant_cannot_be_approved(self):
        applicant = self.create_user(
            "inactive.approval@applications.test",
            is_active=False,
        )

        application = self.create_application(applicant=applicant)

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        application.refresh_from_db()

        self.assertEqual(
            application.status,
            SchoolMembershipApplication.Status.PENDING,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

    # --------------------------------------------------
    # Application rejection
    # --------------------------------------------------

    def test_owner_can_reject_application(self):
        applicant = self.create_user("reject@applications.test")
        application = self.create_application(applicant=applicant)

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "reject",
                "review_note": "Insufficient information.",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        application.refresh_from_db()

        self.assertEqual(
            application.status,
            SchoolMembershipApplication.Status.REJECTED,
        )

        self.assertEqual(
            application.review_note,
            "Insufficient information.",
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

    def test_admin_can_reject_application(self):
        admin = self.create_admin()
        applicant = self.create_user("admin.reject@applications.test")
        application = self.create_application(applicant=applicant)

        self.authenticate(admin)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "reject",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        application.refresh_from_db()

        self.assertEqual(
            application.status,
            SchoolMembershipApplication.Status.REJECTED,
        )

    # --------------------------------------------------
    # Review validation and security
    # --------------------------------------------------

    def test_invalid_decision_is_rejected(self):
        application = self.create_application()
        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "activate",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_missing_application_id_is_rejected(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {"decision": "approve"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_non_text_review_note_is_rejected(self):
        application = self.create_application()
        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "reject",
                "review_note": ["invalid"],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_review_note_over_2000_characters_is_rejected(self):
        application = self.create_application()
        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "reject",
                "review_note": "x" * 2001,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_application_cannot_be_reviewed_twice(self):
        applicant = self.create_user("twice@applications.test")

        application = self.create_application(
            applicant=applicant,
            application_status=(
                SchoolMembershipApplication.Status.REJECTED
            ),
        )

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=applicant,
            ).exists()
        )

    def test_manager_cannot_review_application_from_another_school(self):
        applicant = self.create_user("other.school@applications.test")

        another_school = School.objects.create(
            name="Another Application School",
            status=School.Status.ACTIVE,
            created_by=self.owner,
        )

        application = SchoolMembershipApplication.objects.create(
            school=another_school,
            applicant=applicant,
            requested_role=SchoolMembershipApplication.RequestedRole.TEACHER,
        )

        self.authenticate(self.owner)

        response = self.client.post(
            self.manage_url,
            {
                "application_id": str(application.id),
                "decision": "approve",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=another_school,
                user=applicant,
            ).exists()
        )

    def test_school_admin_cannot_manage_as_owner_role(self):
        admin = self.create_admin()
        self.authenticate(
            admin,
            role=SchoolMembership.Role.SCHOOL_OWNER,
        )

        response = self.client.get(self.manage_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
