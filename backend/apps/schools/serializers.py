from django.utils import timezone
from django.db import transaction
from rest_framework import serializers
from django.db.models import Q

from .models import (
    School,
    SchoolMembership,
    SchoolMemberPermission,
    SchoolInvitation,
    SchoolMembershipApplication,
)
from .permission_registry import SCHOOL_PERMISSION_CHOICES
from .permission_registry import SchoolPermissions


class SchoolRegistrationSerializer(serializers.ModelSerializer):

    class Meta:
        model = School
        fields = [
            "id",
            "name",
            "email",
            "phone_number",
            "address",
            "website",
        ]

        read_only_fields = ["id"]

    def validate_name(self, value):
        value = value.strip()

        if len(value) < 2:
            raise serializers.ValidationError(
                "School name must contain at least 2 characters."
            )

        return value

    def create(self, validated_data):
        request = self.context["request"]

        with transaction.atomic():

            school = School.objects.create(
                created_by=request.user,
                status=School.Status.PENDING,
                **validated_data,
            )

            SchoolMembership.objects.create(
                school=school,
                user=request.user,
                role=SchoolMembership.Role.SCHOOL_OWNER,
                status=SchoolMembership.Status.ACTIVE,
                invited_by=request.user,
            )

        return school


class SchoolSummarySerializer(serializers.ModelSerializer):

    class Meta:
        model = School
        fields = [
            "id",
            "name",
            "slug",
            "email",
            "phone_number",
            "status",
            "created_at",
        ]

        read_only_fields = fields


class SchoolMembershipSerializer(serializers.ModelSerializer):

    school = SchoolSummarySerializer(read_only=True)

    class Meta:
        model = SchoolMembership
        fields = [
            "id",
            "school",
            "role",
            "status",
            "joined_at",
        ]

        read_only_fields = fields


class SchoolMemberPermissionWriteSerializer(serializers.Serializer):

    permission = serializers.ChoiceField(
        choices=SCHOOL_PERMISSION_CHOICES,
    )

    is_granted = serializers.BooleanField()

    def validate(self, attrs):
        membership = self.context["membership"]
        actor_membership = self.context["actor_membership"]

        target_role = membership.role
        actor_role = actor_membership.role
        permission = attrs["permission"]

        # School Owner permissions cannot be overridden.
        if target_role == SchoolMembership.Role.SCHOOL_OWNER:
            raise serializers.ValidationError(
                "A School Owner's permissions cannot be modified."
            )

        # Prevent users from modifying their own permissions.
        if membership.user_id == actor_membership.user_id:
            raise serializers.ValidationError(
                "You cannot modify your own school permissions."
            )

        # School Admins may only manage lower-level school roles.
        if actor_role == SchoolMembership.Role.SCHOOL_ADMIN:

            restricted_roles = {
                SchoolMembership.Role.SCHOOL_OWNER,
                SchoolMembership.Role.SCHOOL_ADMIN,
            }

            if target_role in restricted_roles:
                raise serializers.ValidationError(
                    "School Admins cannot modify the permissions "
                    "of School Owners or other School Admins."
                )

        # Only School Owners may assign or modify subscription permissions.
        if (
            actor_role != SchoolMembership.Role.SCHOOL_OWNER
            and permission == SchoolPermissions.SUBSCRIPTION_MANAGE
        ):
            raise serializers.ValidationError({
                "permission": (
                    "Only a School Owner can assign "
                    "subscription management permission."
                )
            })

        return attrs



class SchoolInvitationCreateSerializer(serializers.ModelSerializer):
    guardian_id = serializers.UUIDField(
        required=False,
        write_only=True,
    )

    class Meta:
        model = SchoolInvitation
        fields = ["email", "role", "guardian_id"]

    def validate_email(self, value):
        email = value.strip().lower()
        actor_membership = self.context["actor_membership"]

        if email == actor_membership.user.email.lower():
            raise serializers.ValidationError(
                "You cannot invite yourself."
            )

        return email

    def validate_role(self, value):
        actor_membership = self.context["actor_membership"]
        actor_role = actor_membership.role

        if value == SchoolMembership.Role.SCHOOL_OWNER:
            raise serializers.ValidationError(
                "A School Owner role cannot be assigned through an invitation."
            )

        if actor_role == SchoolMembership.Role.SCHOOL_ADMIN:
            restricted_roles = {
                SchoolMembership.Role.SCHOOL_OWNER,
                SchoolMembership.Role.SCHOOL_ADMIN,
            }

            if value in restricted_roles:
                raise serializers.ValidationError(
                    "School Admins cannot invite School Owners or other School Admins."
                )

        return value

    def validate(self, attrs):
        actor_membership = self.context["actor_membership"]
        school = actor_membership.school

        email = attrs["email"]
        role = attrs["role"]
        guardian_id = attrs.pop("guardian_id", None)

        if role == SchoolMembership.Role.PARENT:
            if not guardian_id:
                raise serializers.ValidationError({
                    "guardian_id": (
                        "A guardian record is required for parent invitations."
                    )
                })

            from apps.students.models import Guardian

            try:
                guardian = Guardian.objects.get(
                    id=guardian_id,
                    school=school,
                )
            except Guardian.DoesNotExist:
                raise serializers.ValidationError({
                    "guardian_id": (
                        "The selected guardian does not belong to this school."
                    )
                })

            if not guardian.is_active:
                raise serializers.ValidationError({
                    "guardian_id": (
                        "This guardian profile is inactive."
                    )
                })

            if not guardian.email:
                raise serializers.ValidationError({
                    "guardian_id": (
                        "The guardian must have an email address before an invitation can be sent."
                    )
                })

            if guardian.email.strip().lower() != email:
                raise serializers.ValidationError({
                    "email": (
                        "The invitation email must match the guardian's registered email."
                    )
                })

            if (
                guardian.user_id
                and guardian.user.email.strip().lower() != email
            ):
                raise serializers.ValidationError({
                    "guardian_id": (
                        "This guardian is already connected to another account."
                    )
                })

            attrs["guardian"] = guardian

        elif guardian_id:
            raise serializers.ValidationError({
                "guardian_id": (
                    "A guardian record can only be specified for parent invitations."
                )
            })

        existing_membership = SchoolMembership.objects.filter(
            school=school,
            user__email__iexact=email,
            role=role,
            status=SchoolMembership.Status.ACTIVE,
        ).exists()

        if existing_membership:
            raise serializers.ValidationError({
                "email": (
                    "This person already has an active membership with this role in the school."
                )
            })

        existing_invitation = SchoolInvitation.objects.filter(
            school=school,
            email__iexact=email,
            status=SchoolInvitation.Status.PENDING,
        ).exists()

        if existing_invitation:
            raise serializers.ValidationError({
                "email": (
                    "A pending invitation already exists for this email."
                )
            })

        return attrs


class SchoolInvitationAcceptSerializer(serializers.Serializer):
    """
    Validates acceptance of an invitation by the authenticated user.
    """

    token = serializers.CharField(
        write_only=True,
        trim_whitespace=True,
    )

    def validate_token(self, value):
        if len(value) < 32 or len(value) > 256:
            raise serializers.ValidationError(
                "This invitation link is invalid or expired."
            )

        return value



class SchoolMembershipApplicationCreateSerializer(serializers.ModelSerializer):
    """
    Validates membership applications submitted by authenticated
    BaloraEdu users.

    Parent applications must include admission numbers for the
    students they are requesting access to.
    """

    student_admission_numbers = serializers.ListField(
        child=serializers.CharField(
            max_length=50,
            trim_whitespace=True,
        ),
        required=False,
        allow_empty=False,
        max_length=50,
        write_only=True,
    )

    class Meta:
        model = SchoolMembershipApplication
        fields = [
            "requested_role",
            "student_admission_numbers",
        ]

    def validate(self, attrs):
        from apps.students.models import Student

        request = self.context["request"]
        school = self.context["school"]
        applicant = self.context.get("applicant", request.user)
        requested_role = attrs["requested_role"]

        is_parent_application = (
            requested_role == SchoolMembership.Role.PARENT
        )

        admission_numbers = attrs.get("student_admission_numbers", [])

        # Only parent applications may submit student admission numbers.
        if not is_parent_application and admission_numbers:
            raise serializers.ValidationError({
                "student_admission_numbers": (
                    "Student admission numbers can only be provided "
                    "for parent applications."
                )
            })

        # Parent applications must identify at least one student.
        if is_parent_application and not admission_numbers:
            raise serializers.ValidationError({
                "student_admission_numbers": (
                    "Enter at least one student admission number."
                )
            })

        if not applicant.is_active:
            raise serializers.ValidationError(
                "Your account is not active."
            )

        if (
            school.status != School.Status.ACTIVE
            or not school.accepting_applications
        ):
            raise serializers.ValidationError(
                "Applications are currently unavailable for this school."
            )

        # Validate the submitted student admission numbers.
        if is_parent_application:
            cleaned_numbers = [
                number.strip()
                for number in admission_numbers
            ]

            normalized_numbers = [
                number.casefold()
                for number in cleaned_numbers
            ]

            if len(normalized_numbers) != len(set(normalized_numbers)):
                raise serializers.ValidationError({
                    "student_admission_numbers": (
                        "You cannot enter the same admission number more than once."
                    )
                })

            student_query = Q()

            for number in cleaned_numbers:
                student_query |= Q(admission_number__iexact=number)

            students = Student.objects.filter(
                student_query,
                school=school,
                status=Student.Status.ACTIVE,
            )

            students_by_number = {
                student.admission_number.casefold(): student
                for student in students
            }

            missing_numbers = [
                number
                for number in cleaned_numbers
                if number.casefold() not in students_by_number
            ]

            if missing_numbers:
                raise serializers.ValidationError({
                    "student_admission_numbers": {
                        "detail": (
                            "Some admission numbers are invalid, inactive, "
                            "or do not belong to this school."
                        ),
                        "invalid_numbers": missing_numbers,
                    }
                })

            attrs["_requested_students"] = [
                students_by_number[number.casefold()]
                for number in normalized_numbers
            ]

        existing_membership = SchoolMembership.objects.filter(
            school=school,
            user=applicant,
            role=requested_role,
        ).first()

        if existing_membership:
            if existing_membership.status == SchoolMembership.Status.ACTIVE:
                raise serializers.ValidationError({
                    "requested_role": (
                        "You already have an active membership "
                        "with this role."
                    )
                })

            if existing_membership.status == SchoolMembership.Status.SUSPENDED:
                raise serializers.ValidationError({
                    "requested_role": (
                        "Your membership with this role is suspended. "
                        "Contact the school administrator."
                    )
                })

            if existing_membership.status == SchoolMembership.Status.INVITED:
                raise serializers.ValidationError({
                    "requested_role": (
                        "You already have an invitation for this role. "
                        "Please accept it instead."
                    )
                })

            if existing_membership.status == SchoolMembership.Status.REVOKED:
                raise serializers.ValidationError({
                    "requested_role": (
                        "Your previous membership was revoked. "
                        "Contact the school administrator."
                    )
                })

        existing_invitation = SchoolInvitation.objects.filter(
            school=school,
            email__iexact=applicant.email.strip(),
            role=requested_role,
            status=SchoolInvitation.Status.PENDING,
            expires_at__gt=timezone.now(),
        ).exists()

        if existing_invitation:
            raise serializers.ValidationError({
                "requested_role": (
                    "You already have a pending invitation for this role. "
                    "Please accept it instead."
                )
            })

        existing_application = SchoolMembershipApplication.objects.filter(
            school=school,
            applicant=applicant,
            requested_role=requested_role,
            status=SchoolMembershipApplication.Status.PENDING,
        ).exists()

        if existing_application:
            raise serializers.ValidationError({
                "requested_role": (
                    "You already have a pending application for this role."
                )
            })

        return attrs

    def create(self, validated_data):
        from .models import SchoolMembershipApplicationStudent

        requested_students = validated_data.pop(
            "_requested_students",
            [],
        )

        validated_data.pop("student_admission_numbers", None)

        with transaction.atomic():
            application = super().create(validated_data)

            if requested_students:
                SchoolMembershipApplicationStudent.objects.bulk_create([
                    SchoolMembershipApplicationStudent(
                        application=application,
                        student=student,
                    )
                    for student in requested_students
                ])

        return application


class MySchoolMembershipApplicationSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source="school.name", read_only=True)
    school_slug = serializers.CharField(source="school.slug", read_only=True)

    class Meta:
        model = SchoolMembershipApplication
        fields = [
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
        ]
        read_only_fields = fields


class PublicSchoolSerializer(serializers.ModelSerializer):
    """
    Exposes only information intended for public school discovery.
    """

    class Meta:
        model = School
        fields = [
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
        ]
        read_only_fields = fields