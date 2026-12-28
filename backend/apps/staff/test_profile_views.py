from django.contrib.auth import get_user_model

from rest_framework import status
from rest_framework.test import APITestCase

from apps.schools.models import School, SchoolMembership
from apps.schools.permission_registry import SchoolPermissions
from apps.staff.models import StaffDepartment, StaffProfile


User = get_user_model()


class StaffProfileAPITestBase(APITestCase):

    def setUp(self):
        self.school = School.objects.create(
            name="Staff Profile Test School",
            status=School.Status.ACTIVE,
        )

        self.other_school = School.objects.create(
            name="Another Staff Profile Test School",
            status=School.Status.ACTIVE,
        )

        self.admin = self.create_user("profile-admin@example.com")

        self.create_membership(
            self.admin,
            self.school,
            SchoolMembership.Role.SCHOOL_ADMIN,
        )

        self.list_url = (
            f"/api/schools/{self.school.id}/staff/profiles/"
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
                staff_number=f"PROFILE-EMP-{user.pk}",
                first_name=user.first_name or "Test",
                last_name=user.last_name or "User",
                job_title=role,
                staff_type=staff_type,
                status=StaffProfile.Status.ACTIVE,
            )

        return membership

    def create_department(
        self,
        name="Sciences",
        school=None,
        is_active=True,
    ):
        return StaffDepartment.objects.create(
            school=school or self.school,
            name=name,
            is_active=is_active,
        )

    def create_staff_profile(
        self,
        staff_number="STF001",
        school=None,
        **kwargs,
    ):
        return StaffProfile.objects.create(
            school=school or self.school,
            staff_number=staff_number,
            first_name=kwargs.pop("first_name", "John"),
            last_name=kwargs.pop("last_name", "Doe"),
            job_title=kwargs.pop("job_title", "Administrator"),
            **kwargs,
        )

    def profile_detail_url(self, profile):
        return (
            f"/api/schools/{self.school.id}/staff/"
            f"profiles/{profile.id}/"
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def response_items(self, response):
        if isinstance(response.data, dict):
            return response.data.get("results", [])

        return response.data


class StaffProfileListAPITests(StaffProfileAPITestBase):

    def test_school_admin_can_list_staff_profiles(self):
        profile = self.create_staff_profile()

        self.authenticate(self.admin)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        profile_ids = [
            str(item["id"])
            for item in self.response_items(response)
        ]

        self.assertIn(str(profile.id), profile_ids)

    def test_staff_profile_list_is_isolated_to_requested_school(self):
        local_profile = self.create_staff_profile(
            staff_number="LOCAL001",
        )

        foreign_profile = self.create_staff_profile(
            staff_number="FOREIGN001",
            school=self.other_school,
        )

        self.authenticate(self.admin)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        profile_ids = [
            str(item["id"])
            for item in self.response_items(response)
        ]

        self.assertIn(str(local_profile.id), profile_ids)
        self.assertNotIn(str(foreign_profile.id), profile_ids)

    def test_principal_can_list_staff_profiles(self):
        principal = self.create_user("profile-principal@example.com")

        self.create_membership(
            principal,
            self.school,
            SchoolMembership.Role.PRINCIPAL,
        )

        self.create_staff_profile()

        self.authenticate(principal)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_accountant_can_list_staff_profiles(self):
        accountant = self.create_user("profile-accountant@example.com")

        self.create_membership(
            accountant,
            self.school,
            SchoolMembership.Role.ACCOUNTANT,
        )

        self.authenticate(accountant)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    def test_teacher_can_list_staff_profiles(self):
        teacher = self.create_user("profile-teacher@example.com")

        self.create_membership(
            teacher,
            self.school,
            SchoolMembership.Role.TEACHER,
        )

        self.authenticate(teacher)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    def test_staff_role_can_list_profiles(self):
        staff = self.create_user("profile-staff@example.com")

        self.create_membership(
            staff,
            self.school,
            SchoolMembership.Role.STAFF,
        )

        self.authenticate(staff)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    def test_user_without_membership_cannot_list_profiles(self):
        outsider = self.create_user("profile-outsider@example.com")

        self.authenticate(outsider)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_list_profiles(self):
        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_suspended_membership_cannot_list_profiles(self):
        user = self.create_user("profile-suspended@example.com")

        self.create_membership(
            user,
            self.school,
            SchoolMembership.Role.SCHOOL_ADMIN,
            membership_status=SchoolMembership.Status.SUSPENDED,
        )

        self.authenticate(user)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

class StaffProfileCreationDisabledAPITests(StaffProfileAPITestBase):

    def test_school_admin_cannot_manually_create_staff_profile(self):
        initial_profile_count = StaffProfile.objects.filter(
            school=self.school,
        ).count()

        self.authenticate(self.admin)

        response = self.client.post(
            self.list_url,
            {
                "staff_number": "STF100",
                "first_name": "Jane",
                "last_name": "Smith",
                "job_title": "Accountant",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        self.assertEqual(
            StaffProfile.objects.filter(
                school=self.school,
            ).count(),
            initial_profile_count,
        )
class StaffProfileDetailAPITests(StaffProfileAPITestBase):

    def test_school_admin_can_retrieve_profile(self):
        profile = self.create_staff_profile()

        self.authenticate(self.admin)

        response = self.client.get(
            self.profile_detail_url(profile)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            str(response.data["id"]),
            str(profile.id),
        )

    def test_school_admin_can_update_profile(self):
        profile = self.create_staff_profile()

        self.authenticate(self.admin)

        response = self.client.patch(
            self.profile_detail_url(profile),
            {
                "job_title": "Senior Administrator",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        profile.refresh_from_db()

        self.assertEqual(
            profile.job_title,
            "Senior Administrator",
        )

    def test_staff_profile_from_another_school_is_not_accessible(self):
        foreign_profile = self.create_staff_profile(
            staff_number="FOREIGN002",
            school=self.other_school,
        )

        self.authenticate(self.admin)

        response = self.client.get(
            self.profile_detail_url(foreign_profile)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_principal_can_retrieve_profile(self):
        principal = self.create_user("profile-principal-detail@example.com")

        self.create_membership(
            principal,
            self.school,
            SchoolMembership.Role.PRINCIPAL,
        )

        profile = self.create_staff_profile()

        self.authenticate(principal)

        response = self.client.get(
            self.profile_detail_url(profile)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_principal_cannot_update_profile_by_default(self):
        principal = self.create_user("profile-principal-edit@example.com")

        self.create_membership(
            principal,
            self.school,
            SchoolMembership.Role.PRINCIPAL,
        )

        profile = self.create_staff_profile()

        self.authenticate(principal)

        response = self.client.patch(
            self.profile_detail_url(profile),
            {"job_title": "Updated Title"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_principal_can_update_profile_with_custom_permission(self):
        principal = self.create_user(
            "profile-principal-edit-custom@example.com"
        )

        membership = self.create_membership(
            principal,
            self.school,
            SchoolMembership.Role.PRINCIPAL,
        )

        membership.custom_permissions.create(
            permission=SchoolPermissions.STAFF_MANAGE,
            is_granted=True,
        )

        profile = self.create_staff_profile()

        self.authenticate(principal)

        response = self.client.patch(
            self.profile_detail_url(profile),
            {"job_title": "Senior Teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        profile.refresh_from_db()

        self.assertEqual(
            profile.job_title,
            "Senior Teacher",
        )

    def test_school_admin_can_update_staff_status(self):
        profile = self.create_staff_profile()

        self.authenticate(self.admin)

        response = self.client.patch(
            self.profile_detail_url(profile),
            {"status": StaffProfile.Status.ON_LEAVE},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        profile.refresh_from_db()

        self.assertEqual(
            profile.status,
            StaffProfile.Status.ON_LEAVE,
        )

    def test_school_admin_can_reassign_department(self):
        old_department = self.create_department("Sciences")

        new_department = self.create_department("Administration")

        profile = self.create_staff_profile(
            department=old_department,
        )

        self.authenticate(self.admin)

        response = self.client.patch(
            self.profile_detail_url(profile),
            {"department": str(new_department.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        profile.refresh_from_db()

        self.assertEqual(
            profile.department_id,
            new_department.id,
        )

    def test_existing_staff_can_keep_inactive_department(self):
        department = self.create_department("Sciences")

        profile = self.create_staff_profile(
            department=department,
        )

        department.is_active = False
        department.save()

        self.authenticate(self.admin)

        response = self.client.patch(
            self.profile_detail_url(profile),
            {"job_title": "Senior Teacher"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        profile.refresh_from_db()

        self.assertEqual(
            profile.department_id,
            department.id,
        )

    def test_staff_cannot_be_reassigned_to_inactive_department(self):
        department = self.create_department(
            "Inactive Department",
            is_active=False,
        )

        profile = self.create_staff_profile()

        self.authenticate(self.admin)

        response = self.client.patch(
            self.profile_detail_url(profile),
            {"department": str(department.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_staff_number_cannot_be_changed_to_duplicate(self):
        first = self.create_staff_profile(
            staff_number="STF501",
        )

        self.create_staff_profile(
            staff_number="STF502",
        )

        self.authenticate(self.admin)

        response = self.client.patch(
            self.profile_detail_url(first),
            {"staff_number": "STF502"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_school_field_cannot_be_changed(self):
        profile = self.create_staff_profile()

        self.authenticate(self.admin)

        response = self.client.patch(
            self.profile_detail_url(profile),
            {"school": str(self.other_school.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        profile.refresh_from_db()

        self.assertEqual(
            profile.school_id,
            self.school.id,
        )

    def test_invalid_termination_date_is_rejected(self):
        profile = self.create_staff_profile(
            employment_date="2025-01-01",
        )

        self.authenticate(self.admin)

        response = self.client.patch(
            self.profile_detail_url(profile),
            {"termination_date": "2024-01-01"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_profile_cannot_be_deleted(self):
        profile = self.create_staff_profile()

        self.authenticate(self.admin)

        response = self.client.delete(
            self.profile_detail_url(profile)
        )

        self.assertIn(
            response.status_code,
            [
                status.HTTP_403_FORBIDDEN,
                status.HTTP_405_METHOD_NOT_ALLOWED,
            ],
        )

        self.assertTrue(
            StaffProfile.objects.filter(
                pk=profile.pk,
            ).exists()
        )

class StaffProfileRoleManagementAPITests(StaffProfileAPITestBase):

    def role_management_url(self, profile):
        return (
            f"/api/schools/{self.school.id}/staff/"
            f"profiles/{profile.id}/roles/"
        )

    def create_teacher_profile(self, email="role-teacher@example.com"):
        teacher = self.create_user(email)

        self.create_membership(
            teacher,
            self.school,
            SchoolMembership.Role.TEACHER,
        )

        return teacher, StaffProfile.objects.get(
            school=self.school,
            user=teacher,
        )

    def create_non_teaching_profile(
        self,
        email="role-staff@example.com",
    ):
        staff = self.create_user(email)

        self.create_membership(
            staff,
            self.school,
            SchoolMembership.Role.STAFF,
        )

        return staff, StaffProfile.objects.get(
            school=self.school,
            user=staff,
        )

    def test_school_admin_can_add_another_role(self):
        teacher, profile = self.create_teacher_profile()

        original_staff_number = profile.staff_number
        original_job_title = profile.job_title

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "add",
                "role": SchoolMembership.Role.VICE_PRINCIPAL,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.TEACHER,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.VICE_PRINCIPAL,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()
        )

        profile.refresh_from_db()

        self.assertEqual(profile.staff_number, original_staff_number)
        self.assertEqual(profile.job_title, original_job_title)

        self.assertEqual(
            StaffProfile.objects.filter(
                school=self.school,
                user=teacher,
            ).count(),
            1,
        )

    def test_school_admin_can_change_an_existing_role(self):
        teacher, profile = self.create_teacher_profile(
            "role-change@example.com"
        )

        original_staff_number = profile.staff_number
        original_staff_type = profile.staff_type
        original_status = profile.status

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "change",
                "current_role": SchoolMembership.Role.TEACHER,
                "role": SchoolMembership.Role.VICE_PRINCIPAL,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.TEACHER,
            ).exists()
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.VICE_PRINCIPAL,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()
        )

        profile.refresh_from_db()

        self.assertEqual(profile.staff_number, original_staff_number)
        self.assertEqual(profile.staff_type, original_staff_type)
        self.assertEqual(profile.status, original_status)

        self.assertEqual(
            StaffProfile.objects.filter(
                school=self.school,
                user=teacher,
            ).count(),
            1,
        )

    def test_school_admin_can_remove_one_role_without_affecting_another(self):
        teacher, profile = self.create_teacher_profile(
            "role-remove@example.com"
        )

        SchoolMembership.objects.create(
            school=self.school,
            user=teacher,
            role=SchoolMembership.Role.PRINCIPAL,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "remove",
                "current_role": SchoolMembership.Role.PRINCIPAL,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.TEACHER,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.PRINCIPAL,
                status=SchoolMembership.Status.REVOKED,
            ).exists()
        )

        self.assertEqual(
            StaffProfile.objects.filter(
                school=self.school,
                user=teacher,
            ).count(),
            1,
        )

        self.assertEqual(response.data["action"], "remove")
        self.assertEqual(
            response.data["role"],
            SchoolMembership.Role.PRINCIPAL,
        )

    def test_school_admin_cannot_remove_last_active_staff_role(self):
        teacher, profile = self.create_teacher_profile(
            "role-remove-last@example.com"
        )

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "remove",
                "current_role": SchoolMembership.Role.TEACHER,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
            response.data,
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.TEACHER,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()
        )

    def test_school_owner_can_assign_school_admin(self):
        owner = self.create_user("role-owner@example.com")

        self.create_membership(
            owner,
            self.school,
            SchoolMembership.Role.SCHOOL_OWNER,
        )

        staff, profile = self.create_non_teaching_profile(
            "role-admin-target@example.com"
        )

        self.authenticate(owner)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "add",
                "role": SchoolMembership.Role.SCHOOL_ADMIN,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=staff,
                role=SchoolMembership.Role.SCHOOL_ADMIN,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()
        )

    def test_school_admin_cannot_assign_school_admin(self):
        teacher, profile = self.create_teacher_profile(
            "role-protected-target@example.com"
        )

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "add",
                "role": SchoolMembership.Role.SCHOOL_ADMIN,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.SCHOOL_ADMIN,
            ).exists()
        )

    def test_school_admin_cannot_change_protected_role(self):
        staff = self.create_user("role-protected-current@example.com")

        self.create_membership(
            staff,
            self.school,
            SchoolMembership.Role.SCHOOL_ADMIN,
        )

        profile = self.create_staff_profile(
            staff_number="PROTECTED001",
            user=staff,
            staff_type=StaffProfile.StaffType.NON_TEACHING,
        )

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "change",
                "current_role": SchoolMembership.Role.SCHOOL_ADMIN,
                "role": SchoolMembership.Role.ACCOUNTANT,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=staff,
                role=SchoolMembership.Role.SCHOOL_ADMIN,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()
        )

    def test_principal_cannot_manage_staff_roles(self):
        principal = self.create_user("role-principal@example.com")

        self.create_membership(
            principal,
            self.school,
            SchoolMembership.Role.PRINCIPAL,
        )

        teacher, profile = self.create_teacher_profile(
            "role-principal-target@example.com"
        )

        self.authenticate(principal)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "add",
                "role": SchoolMembership.Role.VICE_PRINCIPAL,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.VICE_PRINCIPAL,
            ).exists()
        )

    def test_teaching_staff_can_be_assigned_accountant_role(self):
        teacher, profile = self.create_teacher_profile(
            "role-incompatible@example.com"
        )

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "add",
                "role": SchoolMembership.Role.ACCOUNTANT,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        self.assertTrue(
            SchoolMembership.objects.filter(
                school=self.school,
                user=teacher,
                role=SchoolMembership.Role.ACCOUNTANT,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()
        )

    def test_existing_role_cannot_be_added_twice(self):
        teacher, profile = self.create_teacher_profile(
            "role-duplicate@example.com"
        )

        self.create_membership(
            teacher,
            self.school,
            SchoolMembership.Role.VICE_PRINCIPAL,
        )

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "add",
                "role": SchoolMembership.Role.VICE_PRINCIPAL,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_suspended_existing_role_cannot_be_added_again(self):
        teacher, profile = self.create_teacher_profile(
            "role-suspended-duplicate@example.com"
        )

        self.create_membership(
            teacher,
            self.school,
            SchoolMembership.Role.VICE_PRINCIPAL,
            membership_status=SchoolMembership.Status.SUSPENDED,
        )

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "add",
                "role": SchoolMembership.Role.VICE_PRINCIPAL,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_school_owner_cannot_be_assigned_through_role_management(self):
        teacher, profile = self.create_teacher_profile(
            "role-owner-assignment@example.com"
        )

        owner = self.create_user("role-owner-assigner@example.com")

        self.create_membership(
            owner,
            self.school,
            SchoolMembership.Role.SCHOOL_OWNER,
        )

        self.authenticate(owner)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "add",
                "role": SchoolMembership.Role.SCHOOL_OWNER,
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
                user=teacher,
                role=SchoolMembership.Role.SCHOOL_OWNER,
            ).exists()
        )

    def test_role_management_rejects_profile_without_linked_user(self):
        profile = self.create_staff_profile(
            staff_number="UNLINKED001",
        )

        self.authenticate(self.admin)

        response = self.client.post(
            self.role_management_url(profile),
            {
                "action": "add",
                "role": SchoolMembership.Role.ACCOUNTANT,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )