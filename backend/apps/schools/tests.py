from types import SimpleNamespace

from django.test import TestCase, RequestFactory
from django.contrib.auth import get_user_model

from apps.schools.permission_registry import SCHOOL_PERMISSION_CHOICES

from .models import School, SchoolMembership, SchoolSlugAlias
from .permissions import IsActiveSchoolMember
from apps.staff.models import StaffProfile


User = get_user_model()


class IsActiveSchoolMemberTests(TestCase):

    def setUp(self):
        self.factory = RequestFactory()
        self.permission = IsActiveSchoolMember()

        self.user = User.objects.create_user(
            email="schoolowner@test.com",
            password="TestPassword123!",
            first_name="School",
            last_name="Owner",
        )

        self.school = School.objects.create(
            name="Permission Test School",
            status=School.Status.ACTIVE,
            created_by=self.user,
        )

        self.membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.user,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

    def check_permission(self, user, school_id):
        request = self.factory.get("/")
        request.user = user

        view = SimpleNamespace(
            kwargs={"school_id": school_id}
        )

        return self.permission.has_permission(request, view)

    def test_active_member_of_active_school_is_allowed(self):
        self.assertTrue(
            self.check_permission(self.user, self.school.id)
        )

    def test_pending_school_is_denied(self):
        self.school.status = School.Status.PENDING
        self.school.save()

        self.assertFalse(
            self.check_permission(self.user, self.school.id)
        )

    def test_suspended_membership_is_denied(self):
        self.membership.status = SchoolMembership.Status.SUSPENDED
        self.membership.save()

        self.assertFalse(
            self.check_permission(self.user, self.school.id)
        )

    def test_revoked_membership_is_denied(self):
        self.membership.status = SchoolMembership.Status.REVOKED
        self.membership.save()

        self.assertFalse(
            self.check_permission(self.user, self.school.id)
        )

    def test_user_without_membership_is_denied(self):
        another_user = User.objects.create_user(
            email="outsider@test.com",
            password="TestPassword123!",
            first_name="Outside",
            last_name="User",
        )

        self.assertFalse(
            self.check_permission(another_user, self.school.id)
        )

    def test_missing_school_id_is_denied(self):
        request = self.factory.get("/")
        request.user = self.user

        view = SimpleNamespace(kwargs={})

        self.assertFalse(
            self.permission.has_permission(request, view)
        )

    def test_unauthenticated_user_is_denied(self):
        request = self.factory.get("/")
        request.user = SimpleNamespace(is_authenticated=False)

        view = SimpleNamespace(
            kwargs={"school_id": self.school.id}
        )

        self.assertFalse(
            self.permission.has_permission(request, view)
        )

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient


class SchoolWorkspaceAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.owner = User.objects.create_user(
            email="workspaceowner@test.com",
            password="TestPassword123!",
            first_name="Workspace",
            last_name="Owner",
        )

        self.outsider = User.objects.create_user(
            email="outsiderworkspace@test.com",
            password="TestPassword123!",
            first_name="Outside",
            last_name="User",
        )

        self.school = School.objects.create(
            name="Workspace API Test School",
            status=School.Status.ACTIVE,
            created_by=self.owner,
        )

        self.membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.owner,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.url = reverse(
            "school_workspace",
            kwargs={"school_id": self.school.id},
        )

    def test_active_school_member_can_access_workspace(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], self.school.name)

    def test_outsider_cannot_access_workspace(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_suspended_membership_cannot_access_workspace(self):
        self.membership.status = SchoolMembership.Status.SUSPENDED
        self.membership.save()

        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_pending_school_owner_can_access_workspace(self):
        self.school.status = School.Status.PENDING
        self.school.save()

        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], School.Status.PENDING)

    def test_suspended_school_cannot_be_accessed(self):
        self.school.status = School.Status.SUSPENDED
        self.school.save()

        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


    def test_archived_school_cannot_be_accessed(self):
        self.school.status = School.Status.ARCHIVED
        self.school.save()

        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_user_cannot_access_workspace(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

from apps.schools.permissions import HasSchoolRole


class HasSchoolRoleTests(TestCase):

    def setUp(self):
        self.factory = RequestFactory()
        self.permission = HasSchoolRole()

        self.user = User.objects.create_user(
            email="rbacowner@test.com",
            password="TestPassword123!",
            first_name="RBAC",
            last_name="Owner",
        )

        self.school = School.objects.create(
            name="RBAC Test School",
            status=School.Status.ACTIVE,
            created_by=self.user,
        )

        self.membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.user,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

    def check_role_permission(self, required_roles):
        request = self.factory.get("/")
        request.user = self.user

        view = SimpleNamespace(
            kwargs={"school_id": self.school.id},
            required_school_roles=required_roles,
        )

        return self.permission.has_permission(request, view)

    def test_school_owner_is_allowed(self):
        self.assertTrue(
            self.check_role_permission([
                SchoolMembership.Role.SCHOOL_OWNER,
            ])
        )

    def test_school_admin_is_allowed(self):
        self.membership.role = SchoolMembership.Role.SCHOOL_ADMIN
        self.membership.save()

        self.assertTrue(
            self.check_role_permission([
                SchoolMembership.Role.SCHOOL_ADMIN,
            ])
        )

    def test_teacher_is_denied_administrative_access(self):
        self.membership.role = SchoolMembership.Role.TEACHER
        self.membership.save()

        self.assertFalse(
            self.check_role_permission([
                SchoolMembership.Role.SCHOOL_OWNER,
                SchoolMembership.Role.SCHOOL_ADMIN,
            ])
        )

    def test_empty_required_roles_are_denied(self):
        self.assertFalse(
            self.check_role_permission([])
        )

    def test_inactive_membership_is_denied(self):
        self.membership.status = SchoolMembership.Status.SUSPENDED
        self.membership.save()

        self.assertFalse(
            self.check_role_permission([
                SchoolMembership.Role.SCHOOL_OWNER,
            ])
        )

    def test_all_seven_roles_can_be_authorized(self):
        all_roles = [
            SchoolMembership.Role.SCHOOL_OWNER,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.PRINCIPAL,
            SchoolMembership.Role.ACCOUNTANT,
            SchoolMembership.Role.TEACHER,
            SchoolMembership.Role.PARENT,
            SchoolMembership.Role.STUDENT,
        ]

        for role in all_roles:
            with self.subTest(role=role):
                self.membership.role = role
                self.membership.status = SchoolMembership.Status.ACTIVE
                self.membership.save()

                if role in [
                    SchoolMembership.Role.PRINCIPAL,
                    SchoolMembership.Role.ACCOUNTANT,
                    SchoolMembership.Role.TEACHER,
                ]:
                    staff_type = (
                        StaffProfile.StaffType.NON_TEACHING
                        if role == SchoolMembership.Role.ACCOUNTANT
                        else StaffProfile.StaffType.TEACHING
                    )

                    StaffProfile.objects.update_or_create(
                        school=self.school,
                        user=self.user,
                        defaults={
                            "staff_number": "TEST-ROLE-001",
                            "first_name": "Role",
                            "last_name": "Tester",
                            "job_title": role,
                            "staff_type": staff_type,
                            "status": StaffProfile.Status.ACTIVE,
                        },
                    )

                self.assertTrue(
                    self.check_role_permission([role])
                )

from apps.schools.permissions import HasSchoolPermission
from apps.schools.role_permissions import SchoolPermissions


class HasSchoolPermissionTests(TestCase):

    def setUp(self):
        self.factory = RequestFactory()
        self.permission = HasSchoolPermission()

        self.user = User.objects.create_user(
            email="featuretest@test.com",
            password="TestPassword123!",
            first_name="Feature",
            last_name="Tester",
        )

        self.school = School.objects.create(
            name="Feature Permission Test School",
            status=School.Status.ACTIVE,
            created_by=self.user,
        )

        self.membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.user,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

    def create_employee_profile(self, role):
        staff_type = (
            StaffProfile.StaffType.TEACHING
            if role == SchoolMembership.Role.TEACHER
            else StaffProfile.StaffType.NON_TEACHING
        )

        StaffProfile.objects.update_or_create(
            school=self.school,
            user=self.user,
            defaults={
                "staff_number": "FEATURE-TEST-001",
                "first_name": "Feature",
                "last_name": "Tester",
                "job_title": role,
                "staff_type": staff_type,
                "status": StaffProfile.Status.ACTIVE,
            },
        )

    def check_feature_permission(self, required_permission):
        request = self.factory.get("/")
        request.user = self.user

        view = SimpleNamespace(
            kwargs={"school_id": self.school.id},
            required_school_permission=required_permission,
        )

        return self.permission.has_permission(request, view)

    def test_owner_can_manage_students(self):
        self.assertTrue(
            self.check_feature_permission(
                SchoolPermissions.STUDENTS_MANAGE
            )
        )

    def test_accountant_can_manage_fees(self):
        self.membership.role = SchoolMembership.Role.ACCOUNTANT
        self.membership.save()
        self.create_employee_profile(SchoolMembership.Role.ACCOUNTANT)

        self.assertTrue(
            self.check_feature_permission(
                SchoolPermissions.FEES_MANAGE
            )
        )

    def test_teacher_cannot_manage_staff(self):
        self.membership.role = SchoolMembership.Role.TEACHER
        self.membership.save()
        self.create_employee_profile(SchoolMembership.Role.TEACHER)

        self.assertFalse(
            self.check_feature_permission(
                SchoolPermissions.STAFF_MANAGE
            )
        )

    def test_parent_cannot_manage_fees(self):
        self.membership.role = SchoolMembership.Role.PARENT
        self.membership.save()

        self.assertFalse(
            self.check_feature_permission(
                SchoolPermissions.FEES_MANAGE
            )
        )

    def test_student_cannot_manage_examinations(self):
        self.membership.role = SchoolMembership.Role.STUDENT
        self.membership.save()

        self.assertFalse(
            self.check_feature_permission(
                SchoolPermissions.EXAMS_MANAGE
            )
        )

    def test_suspended_membership_is_denied(self):
        self.membership.status = SchoolMembership.Status.SUSPENDED
        self.membership.save()

        self.assertFalse(
            self.check_feature_permission(
                SchoolPermissions.STUDENTS_VIEW
            )
        )

    def test_missing_required_permission_is_denied(self):
        request = self.factory.get("/")
        request.user = self.user

        view = SimpleNamespace(
            kwargs={"school_id": self.school.id},
        )

        self.assertFalse(
            self.permission.has_permission(request, view)
        )

from apps.schools.models import SchoolMemberPermission



class CustomSchoolPermissionTests(TestCase):

    def setUp(self):
        self.factory = RequestFactory()
        self.permission = HasSchoolPermission()

        self.user = User.objects.create_user(
            email="custompermission@test.com",
            password="TestPassword123!",
            first_name="Custom",
            last_name="Permission",
        )

        self.school = School.objects.create(
            name="Custom Permission Test School",
            status=School.Status.ACTIVE,
            created_by=self.user,
        )

        self.membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.user,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.ACTIVE,
        )

        StaffProfile.objects.create(
            school=self.school,
            user=self.user,
            staff_number="CUSTOM-TEST-001",
            first_name="Custom",
            last_name="Permission",
            job_title="Teacher",
            staff_type=StaffProfile.StaffType.TEACHING,
            status=StaffProfile.Status.ACTIVE,
        )

    def check_permission(self, required_permission, selected_role=None):
        selected_role = selected_role or self.membership.role

        request = self.factory.get(
            "/",
            HTTP_X_SCHOOL_ROLE=selected_role,
        )
        request.user = self.user

        view = SimpleNamespace(
            kwargs={"school_id": self.school.id},
            required_school_permission=required_permission,
        )

        return self.permission.has_permission(request, view)

    def test_custom_permission_can_grant_access(self):
        SchoolMemberPermission.objects.create(
            membership=self.membership,
            permission=SchoolPermissions.STUDENTS_MANAGE,
            is_granted=True,
            assigned_by=self.user,
        )

        self.assertTrue(
            self.check_permission(SchoolPermissions.STUDENTS_MANAGE)
        )

    def test_custom_permission_can_deny_default_access(self):
        SchoolMemberPermission.objects.create(
            membership=self.membership,
            permission=SchoolPermissions.ATTENDANCE_MANAGE,
            is_granted=False,
            assigned_by=self.user,
        )

        self.assertFalse(
            self.check_permission(SchoolPermissions.ATTENDANCE_MANAGE)
        )

    def test_default_role_permissions_apply_without_override(self):
        self.assertTrue(
            self.check_permission(SchoolPermissions.ATTENDANCE_MANAGE)
        )

    def test_staff_can_view_academics_but_cannot_manage_them(self):
        SchoolMembership.objects.create(
            school=self.school,
            user=self.user,
            role=SchoolMembership.Role.STAFF,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.assertTrue(
            self.check_permission(
                SchoolPermissions.ACADEMICS_VIEW,
                selected_role=SchoolMembership.Role.STAFF,
            )
        )

        self.assertFalse(
            self.check_permission(
                SchoolPermissions.ACADEMICS_MANAGE,
                selected_role=SchoolMembership.Role.STAFF,
            )
        )

        self.assertTrue(
            self.check_permission(
                SchoolPermissions.TIMETABLES_VIEW,
                selected_role=SchoolMembership.Role.STAFF,
            )
        )

    def create_principal_membership(self):
        return SchoolMembership.objects.create(
            school=self.school,
            user=self.user,
            role=SchoolMembership.Role.PRINCIPAL,
            status=SchoolMembership.Status.ACTIVE,
        )


    def test_principal_permissions_apply_when_teacher_is_selected(self):
        self.create_principal_membership()

        self.assertTrue(
            self.check_permission(
                SchoolPermissions.STUDENTS_MANAGE,
                selected_role=SchoolMembership.Role.TEACHER,
            )
        )


    def test_principal_permissions_apply_when_principal_is_selected(self):
        self.create_principal_membership()

        self.assertTrue(
            self.check_permission(
                SchoolPermissions.STUDENTS_MANAGE,
                selected_role=SchoolMembership.Role.PRINCIPAL,
            )
        )


    def test_custom_denial_does_not_cancel_another_roles_default_permission(self):
        SchoolMemberPermission.objects.create(
            membership=self.membership,
            permission=SchoolPermissions.ATTENDANCE_MANAGE,
            is_granted=False,
            assigned_by=self.user,
        )

        self.create_principal_membership()

        self.assertTrue(
            self.check_permission(
                SchoolPermissions.ATTENDANCE_MANAGE,
                selected_role=SchoolMembership.Role.TEACHER,
            )
        )


    def test_custom_grant_does_not_leak_into_another_role(self):
        self.membership.role = SchoolMembership.Role.STUDENT
        self.membership.save(update_fields=["role"])

        SchoolMemberPermission.objects.create(
            membership=self.membership,
            permission=SchoolPermissions.STUDENTS_MANAGE,
            is_granted=True,
            assigned_by=self.user,
        )

        parent_membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.user,
            role=SchoolMembership.Role.PARENT,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.assertFalse(
            self.check_permission(
                SchoolPermissions.STUDENTS_MANAGE,
                selected_role=SchoolMembership.Role.PARENT,
            )
        )

    def test_school_owner_retains_full_access(self):
        self.membership.role = SchoolMembership.Role.SCHOOL_OWNER
        self.membership.save()

        SchoolMemberPermission.objects.create(
            membership=self.membership,
            permission=SchoolPermissions.STUDENTS_MANAGE,
            is_granted=False,
            assigned_by=self.user,
        )

        self.assertTrue(
            self.check_permission(SchoolPermissions.STUDENTS_MANAGE)
        )

    def test_unassigned_permission_is_denied(self):
        self.assertFalse(
            self.check_permission(SchoolPermissions.STAFF_MANAGE)
        )

    def test_registered_permission_can_be_saved(self):
        custom_permission = SchoolMemberPermission.objects.create(
            membership=self.membership,
            permission=SchoolPermissions.STUDENTS_MANAGE,
            is_granted=True,
            assigned_by=self.user,
        )

        self.assertEqual(
            custom_permission.permission,
            SchoolPermissions.STUDENTS_MANAGE,
        )

    def test_unregistered_permission_is_rejected(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            SchoolMemberPermission.objects.create(
                membership=self.membership,
                permission="invalid.permission",
                is_granted=True,
                assigned_by=self.user,
            )



class SchoolMemberPermissionAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.owner = User.objects.create_user(
            email="permissionowner@test.com",
            password="TestPassword123!",
            first_name="Permission",
            last_name="Owner",
        )

        self.admin = User.objects.create_user(
            email="permissionadmin@test.com",
            password="TestPassword123!",
            first_name="Permission",
            last_name="Admin",
        )

        self.it_admin = User.objects.create_user(
            email="permissionitadmin@test.com",
            password="TestPassword123!",
            first_name="Permission",
            last_name="IT Admin",
        )

        self.teacher = User.objects.create_user(
            email="permissionteacher@test.com",
            password="TestPassword123!",
            first_name="Permission",
            last_name="Teacher",
        )

        self.school = School.objects.create(
            name="Permission Management API School",
            status=School.Status.ACTIVE,
            created_by=self.owner,
        )

        self.owner_membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.owner,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.admin_membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.admin,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.it_admin_membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.it_admin,
            role=SchoolMembership.Role.IT_ADMINISTRATOR,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.teacher_membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.teacher,
            role=SchoolMembership.Role.TEACHER,
            status=SchoolMembership.Status.ACTIVE,
        )

        StaffProfile.objects.create(
            school=self.school,
            user=self.it_admin,
            staff_number="PERMISSION-IT-ADMIN-001",
            first_name="Permission",
            last_name="IT Admin",
            job_title="IT Administrator",
            staff_type=StaffProfile.StaffType.NON_TEACHING,
            status=StaffProfile.Status.ACTIVE,
        )

        StaffProfile.objects.create(
            school=self.school,
            user=self.teacher,
            staff_number="PERMISSION-TEACHER-001",
            first_name="Permission",
            last_name="Teacher",
            job_title="Teacher",
            staff_type=StaffProfile.StaffType.TEACHING,
            status=StaffProfile.Status.ACTIVE,
        )

        self.list_url = reverse(
            "school_member_permissions",
            kwargs={
                "school_id": self.school.id,
                "membership_id": self.teacher_membership.id,
            },
        )

        self.detail_url = reverse(
            "school_member_permission_detail",
            kwargs={
                "school_id": self.school.id,
                "membership_id": self.teacher_membership.id,
                "permission": SchoolPermissions.STUDENTS_MANAGE,
            },
        )

        self.my_permissions_url = reverse(
            "my_school_permissions",
            kwargs={
                "school_id": self.school.id,
            },
        )

    def authenticate(self, user, selected_role=None):
        self.client.force_authenticate(user=user)

        memberships = SchoolMembership.objects.filter(
            school=self.school,
            user=user,
            status=SchoolMembership.Status.ACTIVE,
        )

        if selected_role:
            membership = memberships.get(role=selected_role)
        else:
            membership = memberships.first()

        self.client.credentials(HTTP_X_SCHOOL_ROLE=membership.role)

    def test_teacher_can_view_own_effective_permissions(self):
            self.authenticate(
                self.teacher,
                SchoolMembership.Role.TEACHER,
            )

            response = self.client.get(self.my_permissions_url)

            self.assertEqual(
                response.status_code,
                status.HTTP_200_OK,
            )

            self.assertEqual(
                response.data["membership_id"],
                str(self.teacher_membership.id),
            )

            self.assertEqual(
                response.data["role"],
                SchoolMembership.Role.TEACHER,
            )

    def test_permissions_api_combines_active_role_defaults(self):
        principal_membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.teacher,
            role=SchoolMembership.Role.PRINCIPAL,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.authenticate(
            self.teacher,
            SchoolMembership.Role.TEACHER,
        )

        response = self.client.get(
            self.my_permissions_url,
            HTTP_X_SCHOOL_ROLE=SchoolMembership.Role.TEACHER,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            response.data["role"],
            SchoolMembership.Role.TEACHER,
        )

        permissions = {
            item["permission"]: item
            for item in response.data["permissions"]
        }

        self.assertTrue(
            permissions[SchoolPermissions.STUDENTS_MANAGE]["default_access"]
        )

        self.assertTrue(
            permissions[SchoolPermissions.STUDENTS_MANAGE]["effective_access"]
        )

        self.assertEqual(
            response.data["membership_id"],
            str(self.teacher_membership.id),
        )

    def test_custom_permission_grant_is_reflected(self):
        self.authenticate(
            self.teacher,
            SchoolMembership.Role.TEACHER,
        )

        SchoolMemberPermission.objects.create(
            membership=self.teacher_membership,
            permission="calendar.manage",
            is_granted=True,
            assigned_by=self.owner,
        )

        response = self.client.get(self.my_permissions_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        permissions = {
            item["permission"]: item
            for item in response.data["permissions"]
        }

        self.assertTrue(
            permissions["calendar.manage"]["effective_access"]
        )

        self.assertTrue(
            permissions["calendar.manage"]["custom_override"]
        )

    def test_custom_permission_denial_is_reflected(self):
        self.authenticate(
            self.teacher,
            SchoolMembership.Role.TEACHER,
        )

        SchoolMemberPermission.objects.create(
            membership=self.teacher_membership,
            permission="calendar.view",
            is_granted=False,
            assigned_by=self.owner,
        )

        response = self.client.get(self.my_permissions_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        permissions = {
            item["permission"]: item
            for item in response.data["permissions"]
        }

        self.assertFalse(
            permissions["calendar.view"]["effective_access"]
        )

        self.assertFalse(
            permissions["calendar.view"]["custom_override"]
        )

    def test_user_without_active_school_membership_cannot_view_permissions(self):
        self.authenticate(self.teacher)

        self.teacher_membership.status = SchoolMembership.Status.SUSPENDED
        self.teacher_membership.save()

        response = self.client.get(self.my_permissions_url)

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
            name="Another Permission School",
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

    def test_owner_can_view_member_permissions(self):
        self.authenticate(self.owner)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["permissions"]),
            len(SCHOOL_PERMISSION_CHOICES),
        )

    def test_owner_can_grant_custom_permission(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.list_url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        permission = SchoolMemberPermission.objects.get(
            membership=self.teacher_membership,
            permission=SchoolPermissions.STUDENTS_MANAGE,
        )

        self.assertTrue(permission.is_granted)
        self.assertEqual(permission.assigned_by, self.owner)

    def test_owner_can_deny_default_permission(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.list_url,
            {
                "permission": SchoolPermissions.ATTENDANCE_MANAGE,
                "is_granted": False,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        permission = SchoolMemberPermission.objects.get(
            membership=self.teacher_membership,
            permission=SchoolPermissions.ATTENDANCE_MANAGE,
        )

        self.assertFalse(permission.is_granted)

    def test_repeated_assignment_updates_existing_permission(self):
        self.authenticate(self.owner)

        first_response = self.client.post(
            self.list_url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        second_response = self.client.post(
            self.list_url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": False,
            },
            format="json",
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            SchoolMemberPermission.objects.filter(
                membership=self.teacher_membership,
                permission=SchoolPermissions.STUDENTS_MANAGE,
            ).count(),
            1,
        )

    def test_owner_can_remove_custom_permission(self):
        self.authenticate(self.owner)

        SchoolMemberPermission.objects.create(
            membership=self.teacher_membership,
            permission=SchoolPermissions.STUDENTS_MANAGE,
            is_granted=True,
            assigned_by=self.owner,
        )

        response = self.client.delete(self.detail_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(
            SchoolMemberPermission.objects.filter(
                membership=self.teacher_membership,
                permission=SchoolPermissions.STUDENTS_MANAGE,
            ).exists()
        )

    def test_it_administrator_can_remove_custom_permission(self):
        self.authenticate(self.it_admin)

        SchoolMemberPermission.objects.create(
            membership=self.teacher_membership,
            permission=SchoolPermissions.STUDENTS_MANAGE,
            is_granted=True,
            assigned_by=self.it_admin,
        )

        response = self.client.delete(self.detail_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(
            SchoolMemberPermission.objects.filter(
                membership=self.teacher_membership,
                permission=SchoolPermissions.STUDENTS_MANAGE,
            ).exists()
        )

    def test_admin_can_manage_teacher_permissions(self):
        self.authenticate(self.admin)

        response = self.client.post(
            self.list_url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

    def test_it_administrator_can_manage_teacher_permissions(self):
        self.authenticate(self.it_admin)

        response = self.client.post(
            self.list_url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

    def test_admin_cannot_modify_own_permissions(self):
        self.authenticate(self.admin)

        url = reverse(
            "school_member_permissions",
            kwargs={
                "school_id": self.school.id,
                "membership_id": self.admin_membership.id,
            },
        )

        response = self.client.post(
            url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_it_administrator_cannot_modify_own_permissions(self):
        self.authenticate(self.it_admin)

        url = reverse(
            "school_member_permissions",
            kwargs={
                "school_id": self.school.id,
                "membership_id": self.it_admin_membership.id,
            },
        )

        response = self.client.post(
            url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_admin_cannot_modify_owner_permissions(self):
        self.authenticate(self.admin)

        url = reverse(
            "school_member_permissions",
            kwargs={
                "school_id": self.school.id,
                "membership_id": self.owner_membership.id,
            },
        )

        response = self.client.post(
            url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": False,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_it_administrator_cannot_modify_owner_permissions(self):
        self.authenticate(self.it_admin)

        url = reverse(
            "school_member_permissions",
            kwargs={
                "school_id": self.school.id,
                "membership_id": self.owner_membership.id,
            },
        )

        response = self.client.post(
            url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": False,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_admin_cannot_modify_another_admin_permissions(self):
        another_admin = User.objects.create_user(
            email="anotheradmin@test.com",
            password="TestPassword123!",
            first_name="Another",
            last_name="Admin",
        )

        membership = SchoolMembership.objects.create(
            school=self.school,
            user=another_admin,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.authenticate(self.admin)

        url = reverse(
            "school_member_permissions",
            kwargs={
                "school_id": self.school.id,
                "membership_id": membership.id,
            },
        )

        response = self.client.post(
            url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": False,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_it_administrator_can_modify_school_admin_permissions(self):
        self.authenticate(self.it_admin)

        url = reverse(
            "school_member_permissions",
            kwargs={
                "school_id": self.school.id,
                "membership_id": self.admin_membership.id,
            },
        )

        response = self.client.post(
            url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": False,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

    def test_admin_cannot_assign_subscription_permission(self):
        self.authenticate(self.admin)

        response = self.client.post(
            self.list_url,
            {
                "permission": SchoolPermissions.SUBSCRIPTION_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_it_administrator_cannot_assign_subscription_permission(self):
        self.authenticate(self.it_admin)

        response = self.client.post(
            self.list_url,
            {
                "permission": SchoolPermissions.SUBSCRIPTION_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invalid_permission_is_rejected(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.list_url,
            {
                "permission": "invalid.permission",
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_member_from_another_school_cannot_be_modified(self):
        another_owner = User.objects.create_user(
            email="otherowner@test.com",
            password="TestPassword123!",
            first_name="Other",
            last_name="Owner",
        )

        another_school = School.objects.create(
            name="Another Permission Test School",
            status=School.Status.ACTIVE,
            created_by=another_owner,
        )

        another_membership = SchoolMembership.objects.create(
            school=another_school,
            user=another_owner,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.authenticate(self.owner)

        url = reverse(
            "school_member_permissions",
            kwargs={
                "school_id": self.school.id,
                "membership_id": another_membership.id,
            },
        )

        response = self.client.post(
            url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_pending_school_owner_can_view_member_permissions(self):
        self.school.status = School.Status.PENDING
        self.school.save()

        self.authenticate(self.owner)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_pending_school_owner_can_grant_custom_permission(self):
        self.school.status = School.Status.PENDING
        self.school.save()

        self.authenticate(self.owner)

        response = self.client.post(
            self.list_url,
            {
                "permission": SchoolPermissions.STUDENTS_MANAGE,
                "is_granted": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            SchoolMemberPermission.objects.filter(
                membership=self.teacher_membership,
                permission=SchoolPermissions.STUDENTS_MANAGE,
                is_granted=True,
            ).exists()
        )

    def test_pending_school_owner_can_remove_custom_permission(self):
        self.school.status = School.Status.PENDING
        self.school.save()

        SchoolMemberPermission.objects.create(
            membership=self.teacher_membership,
            permission=SchoolPermissions.STUDENTS_MANAGE,
            is_granted=True,
            assigned_by=self.owner,
        )

        self.authenticate(self.owner)

        response = self.client.delete(self.detail_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(
            SchoolMemberPermission.objects.filter(
                membership=self.teacher_membership,
                permission=SchoolPermissions.STUDENTS_MANAGE,
            ).exists()
        )

    def test_pending_school_admin_cannot_manage_member_permissions(self):
        self.school.status = School.Status.PENDING
        self.school.save()

        self.authenticate(self.admin)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_pending_school_teacher_cannot_manage_member_permissions(self):
        self.school.status = School.Status.PENDING
        self.school.save()

        self.authenticate(self.teacher)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_suspended_school_owner_cannot_manage_member_permissions(self):
        self.school.status = School.Status.SUSPENDED
        self.school.save()

        self.authenticate(self.owner)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_archived_school_owner_cannot_manage_member_permissions(self):
        self.school.status = School.Status.ARCHIVED
        self.school.save()

        self.authenticate(self.owner)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_manage_permissions(self):
        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

class MySchoolAccessStatusAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            email="accessstatus@test.com",
            password="TestPassword123!",
            first_name="Access",
            last_name="Status",
        )

        self.school = School.objects.create(
            name="Access Status Test School",
            status=School.Status.ACTIVE,
            created_by=self.user,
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
            staff_number="ACCESS-STATUS-001",
            first_name="Access",
            last_name="Status",
            job_title="Teacher",
            staff_type=StaffProfile.StaffType.TEACHING,
            status=StaffProfile.Status.ACTIVE,
        )

        self.url = reverse(
            "my-school-access-status",
            kwargs={"school_id": self.school.id},
        )

        self.client.force_authenticate(user=self.user)

    def test_active_employee_is_not_restricted(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["restricted"])

    def test_suspended_employee_is_restricted(self):
        self.staff_profile.status = StaffProfile.Status.SUSPENDED
        self.staff_profile.save()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["restricted"])
        self.assertEqual(response.data["reason"], "suspended")

    def test_employee_on_leave_is_restricted(self):
        self.staff_profile.status = StaffProfile.Status.ON_LEAVE
        self.staff_profile.save()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["restricted"])
        self.assertEqual(response.data["reason"], "on_leave")

    def test_terminated_employee_is_restricted(self):
        self.staff_profile.status = StaffProfile.Status.TERMINATED
        self.staff_profile.save()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["restricted"])
        self.assertEqual(response.data["reason"], "terminated")

    def test_suspended_membership_is_restricted(self):
        self.membership.status = SchoolMembership.Status.SUSPENDED
        self.membership.save()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["restricted"])
        self.assertEqual(response.data["reason"], "membership_suspended")

    def test_revoked_membership_is_restricted(self):
        self.membership.status = SchoolMembership.Status.REVOKED
        self.membership.save()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["restricted"])
        self.assertEqual(response.data["reason"], "membership_revoked")

class SchoolSlugGenerationTests(TestCase):

    def test_first_school_gets_clean_slug(self):
        school = School.objects.create(
            name="Goodness Academy"
        )

        self.assertEqual(
            school.slug,
            "goodness-academy",
        )

    def test_duplicate_school_names_get_unique_slugs(self):
        first = School.objects.create(
            name="Goodness Academy"
        )

        second = School.objects.create(
            name="Goodness Academy"
        )

        third = School.objects.create(
            name="Goodness Academy"
        )

        self.assertEqual(first.slug, "goodness-academy")
        self.assertEqual(second.slug, "goodness-academy-2")
        self.assertEqual(third.slug, "goodness-academy-3")

    def test_existing_slug_is_preserved(self):
        school = School.objects.create(
            name="Goodness Academy",
            slug="goodness-academy-custom",
        )

        school.name = "Goodness International Academy"
        school.save()

        self.assertEqual(
            school.slug,
            "goodness-academy-custom",
        )

class PublicSchoolSlugLookupTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.school = School.objects.create(
            name="Goodness Academy",
            status=School.Status.ACTIVE,
        )

    def test_current_slug_returns_school(self):
        url = reverse(
            "public-school-detail",
            kwargs={"slug": self.school.slug},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["slug"],
            self.school.slug,
        )

    def test_old_slug_alias_returns_canonical_school_slug(self):
        old_slug = "goodness-academy-ed7786ed"

        SchoolSlugAlias.objects.create(
            school=self.school,
            slug=old_slug,
        )

        url = reverse(
            "public-school-detail",
            kwargs={"slug": old_slug},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["id"],
            str(self.school.id),
        )

        self.assertEqual(
            response.data["slug"],
            self.school.slug,
        )

    def test_unknown_slug_returns_404(self):
        url = reverse(
            "public-school-detail",
            kwargs={"slug": "school-that-does-not-exist"},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )