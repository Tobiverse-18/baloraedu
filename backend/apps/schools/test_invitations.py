import hashlib

import re

from datetime import timedelta

from unittest.mock import patch

from apps.students.models import (

    Student,

    Guardian,

)

from django.core import mail

from django.test import TestCase, override_settings

from django.urls import reverse

from django.utils import timezone



from rest_framework import status

from rest_framework.test import APIClient

from apps.staff.models import StaffProfile



from apps.accounts.models import User

from apps.schools.models import (

    School,

    SchoolMembership,

    SchoolInvitation,

)





@override_settings(

    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",

    DEFAULT_FROM_EMAIL="test@baloraedu.com",

    FRONTEND_URL="http://localhost:5173",

)

class SchoolInvitationAPITests(TestCase):



    def setUp(self):

        self.client = APIClient()



        self.owner = User.objects.create_user(

            email="invitationowner@test.com",

            password="TestPassword123!",

            first_name="Invitation",

            last_name="Owner",

        )



        self.school = School.objects.create(

            name="Invitation Test School",

            status=School.Status.ACTIVE,

            created_by=self.owner,

        )



        self.owner_membership = SchoolMembership.objects.create(

            school=self.school,

            user=self.owner,

            role=SchoolMembership.Role.SCHOOL_OWNER,

            status=SchoolMembership.Status.ACTIVE,

        )



        self.it_admin = self.create_user("invitation_it_admin@test.com")



        SchoolMembership.objects.create(

            school=self.school,

            user=self.it_admin,

            role=SchoolMembership.Role.IT_ADMINISTRATOR,

            status=SchoolMembership.Status.ACTIVE,

        )



        StaffProfile.objects.create(

            school=self.school,

            user=self.it_admin,

            staff_number="INVITATION-IT-ADMIN-001",

            first_name="Invitation",

            last_name="IT Admin",

            job_title="IT Administrator",

            staff_type=StaffProfile.StaffType.NON_TEACHING,

            status=StaffProfile.Status.ACTIVE,

        )



        self.create_url = reverse(

            "school_invitations",

            kwargs={"school_id": self.school.id},

        )



        self.accept_url = reverse("accept_school_invitation")



    def authenticate(self, user):

        self.client.force_authenticate(user=user)



    def create_user(self, email):

        return User.objects.create_user(

            email=email,

            password="TestPassword123!",

            first_name="Test",

            last_name="User",

        )



    def create_guardian(

        self,

        email="parent@test.com",

        guardian_user=None,

        is_active=True,

    ):

        return Guardian.objects.create(

            school=self.school,

            first_name="Test",

            last_name="Parent",

            email=email,

            phone_number="08012345678",

            user=guardian_user,

            is_active=is_active,

        )



    def create_invitation(

        self,

        email="invitee@test.com",

        role=SchoolMembership.Role.TEACHER,

        expires_at=None,

        invitation_status=SchoolInvitation.Status.PENDING,

        guardian=None,



    ):

        raw_token = "test-invitation-token-1234567890"



        invitation = SchoolInvitation.objects.create(

            school=self.school,

            email=email,

            role=role,

            guardian=guardian,

            token_hash=hashlib.sha256(

                raw_token.encode("utf-8")

            ).hexdigest(),

            invited_by=self.owner,

            expires_at=(

                expires_at

                if expires_at is not None

                else timezone.now() + timedelta(days=7)

            ),

            status=invitation_status,

        )



        return invitation, raw_token



    def get_email_token(self):

        self.assertEqual(len(mail.outbox), 1)



        message = mail.outbox[0].body



        match = re.search(

            r"/[^/\s]+/invitation\?token=([^\s]+)",

            message,

        )



        self.assertIsNotNone(match)



        return match.group(1)



    def test_parent_can_accept_invitation_and_guardian_is_linked(self):

        email = "parentinvite@test.com"



        guardian = self.create_guardian(

            email=email,

        )



        invitation, raw_token = self.create_invitation(

            email=email,

            role=SchoolMembership.Role.PARENT,

            guardian=guardian,

        )



        parent = self.create_user(email)

        self.authenticate(parent)



        response = self.client.post(

            self.accept_url,

            {"token": raw_token},

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_200_OK,

            response.data,

        )



        membership = SchoolMembership.objects.get(

            school=self.school,

            user=parent,

            role=SchoolMembership.Role.PARENT,

        )



        self.assertEqual(

            membership.status,

            SchoolMembership.Status.ACTIVE,

        )



        guardian.refresh_from_db()



        self.assertEqual(

            guardian.user_id,

            parent.id,

        )



        invitation.refresh_from_db()



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.ACCEPTED,

        )



    # --------------------------------------------------

    # Invitation creation

    # --------------------------------------------------



    def test_owner_can_create_invitation(self):

        self.authenticate(self.owner)



        response = self.client.post(

            self.create_url,

            {

                "email": "newteacher@test.com",

                "role": SchoolMembership.Role.TEACHER,

            },

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_201_CREATED,

        )



        invitation = SchoolInvitation.objects.get(

            email="newteacher@test.com",

            school=self.school,

        )



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.PENDING,

        )



        self.assertEqual(

            invitation.role,

            SchoolMembership.Role.TEACHER,

        )



        self.assertEqual(invitation.invited_by, self.owner)



        self.assertEqual(len(mail.outbox), 1)



        self.assertIn(

            "Invitation Test School",

            mail.outbox[0].body,

        )



    def test_it_administrator_can_invite_school_admin(self):

        it_admin = self.it_admin



        self.authenticate(it_admin)



        response = self.client.post(

            self.create_url,

            {

                "email": "newadmin@test.com",

                "role": SchoolMembership.Role.SCHOOL_ADMIN,

            },

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_201_CREATED,

        )



        self.assertTrue(

            SchoolInvitation.objects.filter(

                school=self.school,

                email="newadmin@test.com",

                role=SchoolMembership.Role.SCHOOL_ADMIN,

            ).exists()

        )



    def test_invitation_email_is_normalised(self):

        self.authenticate(self.owner)



        response = self.client.post(

            self.create_url,

            {

                "email": "  NEWTEACHER@TEST.COM  ",

                "role": SchoolMembership.Role.TEACHER,

            },

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_201_CREATED,

        )



        self.assertTrue(

            SchoolInvitation.objects.filter(

                school=self.school,

                email="newteacher@test.com",

            ).exists()

        )



    def test_owner_cannot_invite_another_school_owner(self):

        self.authenticate(self.owner)



        response = self.client.post(

            self.create_url,

            {

                "email": "anotherowner@test.com",

                "role": SchoolMembership.Role.SCHOOL_OWNER,

            },

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_400_BAD_REQUEST,

        )



        self.assertFalse(

            SchoolInvitation.objects.filter(

                email="anotherowner@test.com",

            ).exists()

        )



    def test_duplicate_pending_invitation_is_rejected(self):

        self.authenticate(self.owner)



        self.client.post(

            self.create_url,

            {

                "email": "duplicate@test.com",

                "role": SchoolMembership.Role.TEACHER,

            },

            format="json",

        )



        response = self.client.post(

            self.create_url,

            {

                "email": "duplicate@test.com",

                "role": SchoolMembership.Role.STAFF,

            },

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_400_BAD_REQUEST,

        )



        self.assertEqual(

            SchoolInvitation.objects.filter(

                school=self.school,

                email="duplicate@test.com",

                status=SchoolInvitation.Status.PENDING,

            ).count(),

            1,

        )



    def test_email_failure_does_not_leave_invitation(self):

        self.authenticate(self.owner)



        with patch(

            "apps.schools.views.send_mail",

            side_effect=Exception("Email service unavailable"),

        ):

            response = self.client.post(

                self.create_url,

                {

                    "email": "emailfailure@test.com",

                    "role": SchoolMembership.Role.TEACHER,

                },

                format="json",

            )



        self.assertEqual(

            response.status_code,

            status.HTTP_503_SERVICE_UNAVAILABLE,

        )



        self.assertFalse(

            SchoolInvitation.objects.filter(

                school=self.school,

                email="emailfailure@test.com",

            ).exists()

        )



    # --------------------------------------------------

    # Invitation management permissions

    # --------------------------------------------------



    def test_teacher_cannot_manage_invitations(self):

        teacher = self.create_user("teacher@test.com")



        SchoolMembership.objects.create(

            school=self.school,

            user=teacher,

            role=SchoolMembership.Role.TEACHER,

            status=SchoolMembership.Status.ACTIVE,

        )



        self.authenticate(teacher)



        response = self.client.get(self.create_url)



        self.assertEqual(

            response.status_code,

            status.HTTP_403_FORBIDDEN,

        )



    def test_school_admin_cannot_invite_another_school_admin(self):

        admin = self.create_user("admin@test.com")



        SchoolMembership.objects.create(

            school=self.school,

            user=admin,

            role=SchoolMembership.Role.SCHOOL_ADMIN,

            status=SchoolMembership.Status.ACTIVE,

        )



        self.authenticate(admin)



        response = self.client.post(

            self.create_url,

            {

                "email": "anotheradmin@test.com",

                "role": SchoolMembership.Role.SCHOOL_ADMIN,

            },

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_400_BAD_REQUEST,

        )



    def test_owner_can_list_school_invitations(self):

        self.create_invitation()



        self.authenticate(self.owner)



        response = self.client.get(self.create_url)



        self.assertEqual(

            response.status_code,

            status.HTTP_200_OK,

        )



        self.assertEqual(len(response.data), 1)



        self.assertEqual(

            response.data[0]["email"],

            "invitee@test.com",

        )



    def test_it_administrator_can_list_school_invitations(self):

        self.create_invitation()



        it_admin = self.it_admin

        self.authenticate(it_admin)



        response = self.client.get(self.create_url)



        self.assertEqual(

            response.status_code,

            status.HTTP_200_OK,

        )



        self.assertEqual(len(response.data), 1)



    def test_listing_expires_old_pending_invitations(self):

        invitation, _ = self.create_invitation(

            expires_at=timezone.now() - timedelta(hours=1),

        )



        self.authenticate(self.owner)



        response = self.client.get(self.create_url)



        self.assertEqual(

            response.status_code,

            status.HTTP_200_OK,

        )



        invitation.refresh_from_db()



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.EXPIRED,

        )



    # --------------------------------------------------

    # Invitation revocation

    # --------------------------------------------------



    def test_owner_can_revoke_pending_invitation(self):

        invitation, _ = self.create_invitation()



        self.authenticate(self.owner)



        url = reverse(

            "school_invitation_revoke",

            kwargs={

                "school_id": self.school.id,

                "invitation_id": invitation.id,

            },

        )



        response = self.client.delete(url)



        self.assertEqual(

            response.status_code,

            status.HTTP_200_OK,

        )



        invitation.refresh_from_db()



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.REVOKED,

        )



    def test_it_administrator_can_revoke_pending_invitation(self):

        invitation, _ = self.create_invitation()



        it_admin = self.it_admin

        self.authenticate(it_admin)



        url = reverse(

            "school_invitation_revoke",

            kwargs={

                "school_id": self.school.id,

                "invitation_id": invitation.id,

            },

        )



        response = self.client.delete(url)



        self.assertEqual(

            response.status_code,

            status.HTTP_200_OK,

        )



        invitation.refresh_from_db()



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.REVOKED,

        )



    # --------------------------------------------------

    # Invitation acceptance

    # --------------------------------------------------



    def test_invited_user_can_accept_invitation(self):

        invitation, raw_token = self.create_invitation()



        invitee = self.create_user("invitee@test.com")



        self.authenticate(invitee)



        response = self.client.post(

            self.accept_url,

            {"token": raw_token},

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_200_OK,

        )



        membership = SchoolMembership.objects.get(

            school=self.school,

            user=invitee,

            role=SchoolMembership.Role.TEACHER,

        )



        self.assertEqual(

            membership.status,

            SchoolMembership.Status.ACTIVE,

        )



        self.assertIsNotNone(membership.joined_at)



        staff_profile = StaffProfile.objects.get(

            school=self.school,

            user=invitee,

        )



        self.assertEqual(

            staff_profile.first_name,

            invitee.first_name,

        )



        self.assertEqual(

            staff_profile.last_name,

            invitee.last_name,

        )



        self.assertEqual(

            staff_profile.staff_type,

            StaffProfile.StaffType.TEACHING,

        )



        self.assertEqual(

            staff_profile.job_title,

            "",

        )



        invitation.refresh_from_db()



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.ACCEPTED,

        )



        self.assertIsNotNone(invitation.accepted_at)



    def test_invited_student_gets_student_profile(self):

        invitation, raw_token = self.create_invitation(

            email="studentinvite@test.com",

            role=SchoolMembership.Role.STUDENT,

        )



        invitee = self.create_user("studentinvite@test.com")



        self.authenticate(invitee)



        response = self.client.post(

            self.accept_url,

            {"token": raw_token},

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_200_OK,

        )



        membership = SchoolMembership.objects.get(

            school=self.school,

            user=invitee,

            role=SchoolMembership.Role.STUDENT,

        )



        self.assertEqual(

            membership.status,

            SchoolMembership.Status.ACTIVE,

        )



        student = Student.objects.get(

            school=self.school,

            user=invitee,

        )



        self.assertTrue(

            student.admission_number.startswith("STU-")

        )



        self.assertEqual(student.first_name, invitee.first_name)

        self.assertEqual(student.last_name, invitee.last_name)

        self.assertEqual(student.email, invitee.email)



        invitation.refresh_from_db()



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.ACCEPTED,

        )



    def test_invitation_token_is_not_stored_in_plain_text(self):

        self.authenticate(self.owner)



        self.client.post(

            self.create_url,

            {

                "email": "secureinvitee@test.com",

                "role": SchoolMembership.Role.TEACHER,

            },

            format="json",

        )



        raw_token = self.get_email_token()



        invitation = SchoolInvitation.objects.get(

            email="secureinvitee@test.com",

        )



        self.assertNotEqual(

            invitation.token_hash,

            raw_token,

        )



        self.assertEqual(

            invitation.token_hash,

            hashlib.sha256(

                raw_token.encode("utf-8")

            ).hexdigest(),

        )



    def test_different_email_cannot_accept_invitation(self):

        invitation, raw_token = self.create_invitation()



        another_user = self.create_user("wronguser@test.com")



        self.authenticate(another_user)



        response = self.client.post(

            self.accept_url,

            {"token": raw_token},

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_403_FORBIDDEN,

        )



        invitation.refresh_from_db()



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.PENDING,

        )



        self.assertFalse(

            SchoolMembership.objects.filter(

                school=self.school,

                user=another_user,

            ).exists()

        )



    def test_expired_invitation_cannot_be_accepted(self):

        invitation, raw_token = self.create_invitation(

            expires_at=timezone.now() - timedelta(hours=1),

        )



        invitee = self.create_user("invitee@test.com")



        self.authenticate(invitee)



        response = self.client.post(

            self.accept_url,

            {"token": raw_token},

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_400_BAD_REQUEST,

        )



        invitation.refresh_from_db()



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.EXPIRED,

        )



    def test_revoked_invitation_cannot_be_accepted(self):

        invitation, raw_token = self.create_invitation(

            invitation_status=SchoolInvitation.Status.REVOKED,

        )



        invitee = self.create_user("invitee@test.com")



        self.authenticate(invitee)



        response = self.client.post(

            self.accept_url,

            {"token": raw_token},

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_400_BAD_REQUEST,

        )



        self.assertFalse(

            SchoolMembership.objects.filter(

                school=self.school,

                user=invitee,

            ).exists()

        )



    def test_accepted_invitation_cannot_be_used_twice(self):

        invitation, raw_token = self.create_invitation()



        invitee = self.create_user("invitee@test.com")



        self.authenticate(invitee)



        first_response = self.client.post(

            self.accept_url,

            {"token": raw_token},

            format="json",

        )



        self.assertEqual(

            first_response.status_code,

            status.HTTP_200_OK,

        )



        second_response = self.client.post(

            self.accept_url,

            {"token": raw_token},

            format="json",

        )



        self.assertEqual(

            second_response.status_code,

            status.HTTP_400_BAD_REQUEST,

        )



        self.assertEqual(

            SchoolMembership.objects.filter(

                school=self.school,

                user=invitee,

            ).count(),

            1,

        )



    def test_suspended_membership_cannot_be_reactivated(self):

        invitation, raw_token = self.create_invitation()



        invitee = self.create_user("invitee@test.com")



        SchoolMembership.objects.create(

            school=self.school,

            user=invitee,

            role=SchoolMembership.Role.TEACHER,

            status=SchoolMembership.Status.SUSPENDED,

        )



        self.authenticate(invitee)



        response = self.client.post(

            self.accept_url,

            {"token": raw_token},

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_403_FORBIDDEN,

        )



        invitation.refresh_from_db()



        self.assertEqual(

            invitation.status,

            SchoolInvitation.Status.PENDING,

        )



    def test_invalid_token_is_rejected(self):

        invitee = self.create_user("invitee@test.com")



        self.authenticate(invitee)



        response = self.client.post(

            self.accept_url,

            {"token": "invalid-token-that-does-not-exist"},

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_400_BAD_REQUEST,

        )



    def test_unauthenticated_user_cannot_accept_invitation(self):

        response = self.client.post(

            self.accept_url,

            {"token": "some-invitation-token"},

            format="json",

        )



        self.assertEqual(

            response.status_code,

            status.HTTP_401_UNAUTHORIZED,

        )
