from django.utils import timezone
from django.db import transaction
from rest_framework import serializers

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
    """
    Validates invitations created by authorised school managers.
    """

    class Meta:
        model = SchoolInvitation
        fields = [
            "email",
            "role",
        ]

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
                    "School Admins cannot invite School Owners "
                    "or other School Admins."
                )

        return value

    def validate(self, attrs):
        actor_membership = self.context["actor_membership"]

        school = actor_membership.school
        email = attrs["email"]
        role = attrs["role"]

        # Prevent invitations for an existing active membership.
        existing_membership = SchoolMembership.objects.filter(
            school=school,
            user__email__iexact=email,
            role=role,
            status=SchoolMembership.Status.ACTIVE,
        ).exists()

        if existing_membership:
            raise serializers.ValidationError({
                "email": (
                    "This person already has an active membership "
                    "with this role in the school."
                )
            })

        # Prevent duplicate pending invitations.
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
    Validates a membership application submitted by an
    authenticated BaloraEdu user.
    """

    class Meta:
        model = SchoolMembershipApplication
        fields = ["requested_role"]

    def validate(self, attrs):
        request = self.context["request"]
        school = self.context["school"]
        requested_role = attrs["requested_role"]

        if not request.user.is_active:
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

        existing_membership = SchoolMembership.objects.filter(
            school=school,
            user=request.user,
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
            email__iexact=request.user.email.strip(),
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
            applicant=request.user,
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