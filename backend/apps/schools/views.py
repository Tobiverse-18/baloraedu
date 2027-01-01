
import hashlib
import secrets
from datetime import timedelta
from apps.accounts.serializers import UserRegistrationSerializer

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .membership_context import get_accessible_school_memberships

from .models import (
    School,
    SchoolSlugAlias,
    SchoolMembership,
    SchoolMemberPermission,
    SchoolInvitation,
    SchoolMembershipApplication,
)

from .permissions import (
    HasSchoolPermission,
    HasSchoolRole,
    IsActiveSchoolMember,
    IsSchoolManagementMember,
    get_user_school_memberships,
)

from .role_permissions import ROLE_PERMISSIONS
from .permission_registry import SCHOOL_PERMISSION_CHOICES

from .serializers import (
    SchoolRegistrationSerializer,
    SchoolMembershipSerializer,
    SchoolMemberPermissionWriteSerializer,
    SchoolInvitationCreateSerializer,
    SchoolInvitationAcceptSerializer,
    SchoolMembershipApplicationCreateSerializer,
    MySchoolMembershipApplicationSerializer,
    PublicSchoolSerializer,
)
class SchoolRegistrationView(generics.CreateAPIView):
    serializer_class = SchoolRegistrationSerializer
    permission_classes = [IsAuthenticated]

class UserSchoolMembershipListView(generics.ListAPIView):
    serializer_class = SchoolMembershipSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            get_accessible_school_memberships(self.request.user)
            .select_related("school")
            .order_by("-created_at")
        )

class MySchoolAccessStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, school_id):
        from apps.staff.models import StaffProfile

        school = get_object_or_404(School, id=school_id)

        employee_roles = [
            SchoolMembership.Role.HEADMASTER,
            SchoolMembership.Role.HEADMISTRESS,
            SchoolMembership.Role.HEAD_OF_SCHOOL,
            SchoolMembership.Role.PRINCIPAL,
            SchoolMembership.Role.VICE_PRINCIPAL,
            SchoolMembership.Role.IT_ADMINISTRATOR,
            SchoolMembership.Role.ACCOUNTANT,
            SchoolMembership.Role.TEACHER,
            SchoolMembership.Role.STAFF,
        ]

        membership = SchoolMembership.objects.filter(
            user=request.user,
            school=school,
            role__in=employee_roles,
        ).first()

        if not membership:
            return Response({"restricted": False})

        staff_profile = StaffProfile.objects.filter(
            user=request.user,
            school=school,
        ).first()

        if not staff_profile:
            return Response({"restricted": False})

        if staff_profile.status != StaffProfile.Status.ACTIVE:
            return Response({
                "restricted": True,
                "reason": staff_profile.status,
                "school": {
                    "id": str(school.id),
                    "name": school.name,
                    "slug": school.slug,
                },
            })

        if membership.status == SchoolMembership.Status.SUSPENDED:
            reason = "membership_suspended"
        elif membership.status == SchoolMembership.Status.REVOKED:
            reason = "membership_revoked"
        else:
            return Response({"restricted": False})

        return Response({
            "restricted": True,
            "reason": reason,
            "school": {
                "id": str(school.id),
                "name": school.name,
                "slug": school.slug,
            },
        })


class SchoolWorkspaceView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolManagementMember]

    def get(self, request, school_id):
        school = get_object_or_404(
            School,
            id=school_id,
            status__in=[
                School.Status.PENDING,
                School.Status.ACTIVE,
            ],
        )

        return Response({
            "id": str(school.id),
            "name": school.name,
            "logo": (
                request.build_absolute_uri(school.logo.url)
                if school.logo
                else None
            ),
            "slug": school.slug,
            "email": school.email,
            "phone_number": school.phone_number,
            "address": school.address,
            "website": school.website,
            "status": school.status,
            "timezone": school.timezone,
        })


class SchoolBrandingView(APIView):
    """
    Returns minimal school branding information
    to authenticated active school members.
    """

    permission_classes = [
        IsAuthenticated,
        IsActiveSchoolMember,
    ]

    def get(self, request, school_id):
        membership = getattr(
            request,
            "school_membership",
            None,
        )

        if (
            membership is None
            or str(membership.school_id) != str(school_id)
        ):
            raise PermissionDenied(
                "Active school membership required."
            )

        school = get_object_or_404(
            School,
            id=school_id,
            status=School.Status.ACTIVE,
        )

        return Response({
            "id": str(school.id),
            "name": school.name,
            "logo": (
                request.build_absolute_uri(school.logo.url)
                if school.logo
                else None
            ),
            "slug": school.slug,
        })

class MySchoolPermissionsView(APIView):
    """
    Returns the authenticated user's effective permissions
    for the selected membership in the requested school.
    """

    permission_classes = [
        IsAuthenticated,
        IsActiveSchoolMember,
    ]

    def get(self, request, school_id):
        membership = getattr(
            request,
            "school_membership",
            None,
        )

        if membership is None or str(membership.school_id) != str(school_id):
            return Response(
                {"detail": "Active school membership required."},
                status=403,
            )

        memberships = list(
            get_user_school_memberships(request, self)
        )

        # Check whether any active role is School Owner.
        owner_access = any(
            item.role == SchoolMembership.Role.SCHOOL_OWNER
            for item in memberships
        )

        # Load custom permissions belonging only to the selected role.
        custom_permissions = {
            item.permission: item
            for item in membership.custom_permissions.all()
        }

        permissions = []

        for permission, label in SCHOOL_PERMISSION_CHOICES:
            selected_custom = custom_permissions.get(permission)

            selected_default_access = (
                permission
                in ROLE_PERMISSIONS.get(membership.role, set())
            )

            other_role_default_access = any(
                permission in ROLE_PERMISSIONS.get(item.role, set())
                for item in memberships
                if item.pk != membership.pk
            )

            default_access = (
                selected_default_access
                or other_role_default_access
            )

            if owner_access:
                effective_access = True
            else:
                selected_access = (
                    selected_custom.is_granted
                    if selected_custom is not None
                    else selected_default_access
                )

                effective_access = (
                    selected_access
                    or other_role_default_access
                )

            permissions.append({
                "permission": permission,
                "label": label,
                "default_access": default_access,
                "custom_override": (
                    selected_custom.is_granted
                    if selected_custom is not None
                    else None
                ),
                "effective_access": effective_access,
            })

        return Response({
            "membership_id": str(membership.id),
            "role": membership.role,
            "permissions": permissions,
        })


class SchoolMemberPermissionListCreateView(APIView):
    """
    Lists, grants and denies custom permissions
    for a member of a specific school.
    """

    permission_classes = [IsAuthenticated, HasSchoolRole]

    required_school_roles = (
        SchoolMembership.Role.SCHOOL_OWNER,
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.IT_ADMINISTRATOR,
    )

    def get_actor_membership(self):
        membership = getattr(
            self.request,
            "school_membership",
            None,
        )

        if (
            membership is None
            or str(membership.school_id) != str(self.kwargs["school_id"])
        ):
            raise PermissionDenied(
                "No valid school membership was selected."
            )

        return membership

    def get_target_membership(self):
        return get_object_or_404(
            SchoolMembership.objects.select_related(
                "school",
                "user",
            ).prefetch_related("custom_permissions"),
            id=self.kwargs["membership_id"],
            school_id=self.kwargs["school_id"],
        )

    def get(self, request, school_id, membership_id):
        actor_membership = self.get_actor_membership()
        target_membership = self.get_target_membership()

        custom_permissions = {
            item.permission: item
            for item in target_membership.custom_permissions.all()
        }

        default_permissions = ROLE_PERMISSIONS.get(
            target_membership.role,
            set(),
        )

        permissions = []

        for permission, label in SCHOOL_PERMISSION_CHOICES:
            custom = custom_permissions.get(permission)
            default_access = permission in default_permissions

            if target_membership.role == SchoolMembership.Role.SCHOOL_OWNER:
                effective_access = True
            elif custom is not None:
                effective_access = custom.is_granted
            else:
                effective_access = default_access

            permissions.append({
                "permission": permission,
                "label": label,
                "default_access": default_access,
                "custom_override": (
                    custom.is_granted if custom else None
                ),
                "effective_access": effective_access,
            })

        return Response({
            "membership_id": str(target_membership.id),
            "member_email": target_membership.user.email,
            "role": target_membership.role,
            "permissions": permissions,
        })

    def post(self, request, school_id, membership_id):
        actor_membership = self.get_actor_membership()
        target_membership = self.get_target_membership()

        serializer = SchoolMemberPermissionWriteSerializer(
            data=request.data,
            context={
                "request": request,
                "membership": target_membership,
                "actor_membership": actor_membership,
            },
        )

        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            permission_record, created = (
                SchoolMemberPermission.objects.update_or_create(
                    membership=target_membership,
                    permission=serializer.validated_data["permission"],
                    defaults={
                        "is_granted": serializer.validated_data["is_granted"],
                        "assigned_by": request.user,
                    },
                )
            )

        return Response(
            {
                "message": (
                    "Permission created successfully."
                    if created
                    else "Permission updated successfully."
                ),
                "permission": permission_record.permission,
                "is_granted": permission_record.is_granted,
            },
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            ),
        )


class SchoolMemberPermissionDetailView(APIView):
    """
    Removes a custom permission override,
    restoring the member's default role access.
    """

    permission_classes = [IsAuthenticated, HasSchoolRole]

    required_school_roles = (
        SchoolMembership.Role.SCHOOL_OWNER,
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.IT_ADMINISTRATOR,
    )

    def delete(self, request, school_id, membership_id, permission):
        actor_membership = getattr(
            request,
            "school_membership",
            None,
        )

        if (
            actor_membership is None
            or str(actor_membership.school_id) != str(school_id)
        ):
            raise PermissionDenied(
                "No valid school membership was selected."
            )

        target_membership = get_object_or_404(
            SchoolMembership,
            id=membership_id,
            school_id=school_id,
        )

        permission_record = get_object_or_404(
            SchoolMemberPermission,
            membership=target_membership,
            permission=permission,
        )

        serializer = SchoolMemberPermissionWriteSerializer(
            data={
                "permission": permission_record.permission,
                "is_granted": permission_record.is_granted,
            },
            context={
                "request": request,
                "membership": target_membership,
                "actor_membership": actor_membership,
            },
        )

        serializer.is_valid(raise_exception=True)

        permission_record.delete()

        return Response(
            {
                "message": (
                    "Custom permission removed. "
                    "The member's default role permission now applies."
                )
            },
            status=status.HTTP_200_OK,
        )


class SchoolInvitationListCreateView(APIView):
    """
    Creates and lists invitations for a school.

    Only School Owners and School Admins can manage invitations.
    """

    permission_classes = [IsAuthenticated, HasSchoolRole]

    required_school_roles = (
        SchoolMembership.Role.SCHOOL_OWNER,
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.IT_ADMINISTRATOR,
    )

    def get_actor_membership(self):
        membership = getattr(
            self.request,
            "school_membership",
            None,
        )

        if (
            membership is None
            or str(membership.school_id) != str(self.kwargs["school_id"])
        ):
            raise PermissionDenied(
                "No valid school membership was selected."
            )

        return membership

    def get(self, request, school_id):
        self.get_actor_membership()

        invitations = (
            SchoolInvitation.objects
            .filter(school_id=school_id)
            .select_related("invited_by")
            .order_by("-created_at")
        )

        now = timezone.now()

        invitations.filter(
            status=SchoolInvitation.Status.PENDING,
            expires_at__lte=now,
        ).update(
            status=SchoolInvitation.Status.EXPIRED
        )

        return Response([
            {
                "id": str(invitation.id),
                "email": invitation.email,
                "role": invitation.role,
                "guardian_id": (
                    str(invitation.guardian_id)
                    if invitation.guardian_id
                    else None
                ),
                "status": invitation.status,
                "invited_by": (
                    invitation.invited_by.email
                    if invitation.invited_by else None
                ),
                "created_at": invitation.created_at,
                "expires_at": invitation.expires_at,
                "accepted_at": invitation.accepted_at,
            }
            for invitation in invitations
        ])

    def post(self, request, school_id):
        actor_membership = self.get_actor_membership()

        raw_token = secrets.token_urlsafe(48)
        token_hash = hashlib.sha256(
            raw_token.encode("utf-8")
        ).hexdigest()

        now = timezone.now()

        serializer = SchoolInvitationCreateSerializer(
            data=request.data,
            context={
                "request": request,
                "actor_membership": actor_membership,
            },
        )

        with transaction.atomic():
            SchoolInvitation.objects.filter(
                school_id=school_id,
                status=SchoolInvitation.Status.PENDING,
                expires_at__lte=now,
            ).update(
                status=SchoolInvitation.Status.EXPIRED
            )

            serializer.is_valid(raise_exception=True)

            invitation = SchoolInvitation.objects.create(
                school_id=school_id,
                email=serializer.validated_data["email"],
                role=serializer.validated_data["role"],
                guardian=serializer.validated_data.get("guardian"),
                invited_by=request.user,
                token_hash=token_hash,
                expires_at=now + timedelta(days=7),
            )

            invitation_url = (
                f"{settings.FRONTEND_URL.rstrip('/')}"
                f"/{invitation.school.slug}/invitation"
                f"?token={raw_token}"
            )

            message = (
                f"Hello,\n\n"
                f"You have been invited to join "
                f"{invitation.school.name} on BaloraEdu.\n\n"
                f"Assigned role: {invitation.get_role_display()}\n\n"
                f"Accept your invitation using this link:\n"
                f"{invitation_url}\n\n"
                f"This invitation expires in 7 days.\n\n"
                f"If you were not expecting this invitation, "
                f"you can safely ignore this email.\n\n"
                f"The BaloraEdu Team"
            )

            try:
                send_mail(
                    subject=f"Invitation to join {invitation.school.name}",
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[invitation.email],
                    fail_silently=False,
                )
            except Exception:
                invitation.delete()

                return Response(
                    {
                        "detail": (
                            "The invitation email could not be sent. "
                            "Please try again later."
                        )
                    },
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

        return Response(
            {
                "message": "Invitation sent successfully.",
                "invitation": {
                    "id": str(invitation.id),
                    "email": invitation.email,
                    "role": invitation.role,
                    "status": invitation.status,
                    "expires_at": invitation.expires_at,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class SchoolInvitationRevokeView(APIView):
    permission_classes = [IsAuthenticated, HasSchoolRole]

    required_school_roles = (
        SchoolMembership.Role.SCHOOL_OWNER,
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.IT_ADMINISTRATOR,
    )

    def delete(self, request, school_id, invitation_id):
        invitation = get_object_or_404(
            SchoolInvitation,
            id=invitation_id,
            school_id=school_id,
            status=SchoolInvitation.Status.PENDING,
        )

        if invitation.expires_at <= timezone.now():
            invitation.status = SchoolInvitation.Status.EXPIRED
        else:
            invitation.status = SchoolInvitation.Status.REVOKED

        invitation.save(
            update_fields=["status", "updated_at"]
        )

        return Response(
            {"message": "Invitation revoked successfully."},
            status=status.HTTP_200_OK,
        )


class AcceptSchoolInvitationView(APIView):
    """
    Accepts an invitation for the authenticated account.

    The invitation determines the school and role.
    The client cannot supply either value.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = SchoolInvitationAcceptSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        raw_token = serializer.validated_data["token"]

        token_hash = hashlib.sha256(
            raw_token.encode("utf-8")
        ).hexdigest()

        with transaction.atomic():
            invitation = (
                SchoolInvitation.objects
                .select_for_update()
                .select_related("school")
                .filter(token_hash=token_hash)
                .first()
            )

            if invitation is None:
                return Response(
                    {"detail": "This invitation is invalid or expired."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if invitation.status != SchoolInvitation.Status.PENDING:
                return Response(
                    {"detail": "This invitation is no longer available."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if invitation.expires_at <= timezone.now():
                invitation.status = SchoolInvitation.Status.EXPIRED
                invitation.save(
                    update_fields=["status", "updated_at"]
                )

                return Response(
                    {"detail": "This invitation has expired."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if (
                request.user.email.strip().lower()
                != invitation.email.strip().lower()
            ):
                return Response(
                    {
                        "detail": (
                            "This invitation was sent to a different "
                            "email address. Sign in using the invited "
                            "account."
                        )
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            # Check that the account and school are active.
            if (
                not request.user.is_active
                or invitation.school.status != School.Status.ACTIVE
            ):
                return Response(
                    {
                        "detail": (
                            "This account or school cannot accept "
                            "the invitation at this time."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Parent invitations must reference a valid
            # guardian record belonging to this school.
            guardian = None

            if invitation.role == SchoolMembership.Role.PARENT:
                from apps.students.models import Guardian

                if invitation.guardian_id is None:
                    return Response(
                        {
                            "detail": (
                                "This parent invitation has no "
                                "associated guardian record."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                try:
                    guardian = (
                        Guardian.objects
                        .select_for_update()
                        .select_related("user")
                        .get(
                            id=invitation.guardian_id,
                            school=invitation.school,
                        )
                    )
                except Guardian.DoesNotExist:
                    return Response(
                        {
                            "detail": (
                                "The associated guardian record "
                                "could not be found."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if not guardian.is_active:
                    return Response(
                        {
                            "detail": (
                                "This guardian profile is inactive. "
                                "Contact the school administrator."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if (
                    not guardian.email
                    or guardian.email.strip().lower()
                    != invitation.email.strip().lower()
                ):
                    return Response(
                        {
                            "detail": (
                                "The guardian email no longer matches "
                                "the invitation email."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if (
                    guardian.user_id is not None
                    and guardian.user_id != request.user.id
                ):
                    return Response(
                        {
                            "detail": (
                                "This guardian profile is already "
                                "connected to another account."
                            )
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

            # Student invitations require a complete name.
            if invitation.role == SchoolMembership.Role.STUDENT:
                first_name = (request.user.first_name or "").strip()
                last_name = (request.user.last_name or "").strip()

                if not first_name or not last_name:
                    return Response(
                        {
                            "detail": (
                                "Please complete your first and last "
                                "name in your BaloraEdu account before "
                                "accepting this student invitation."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            # Employee roles require a StaffProfile.
            employee_roles = (
                SchoolMembership.Role.TEACHER,
                SchoolMembership.Role.PRINCIPAL,
                SchoolMembership.Role.HEADMASTER,
                SchoolMembership.Role.HEADMISTRESS,
                SchoolMembership.Role.HEAD_OF_SCHOOL,
                SchoolMembership.Role.VICE_PRINCIPAL,
                SchoolMembership.Role.IT_ADMINISTRATOR,
                SchoolMembership.Role.ACCOUNTANT,
                SchoolMembership.Role.STAFF,
            )

            staff_profile = None

            if invitation.role in employee_roles:
                from apps.staff.models import StaffProfile

                staff_profile = StaffProfile.objects.filter(
                    school=invitation.school,
                    user=request.user,
                ).first()

                if staff_profile is None:
                    first_name = (request.user.first_name or "").strip()
                    last_name = (request.user.last_name or "").strip()

                    if not first_name or not last_name:
                        return Response(
                            {
                                "detail": (
                                    "Please complete your first and last "
                                    "name in your BaloraEdu account before "
                                    "accepting this staff invitation."
                                )
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )

            membership, created = SchoolMembership.objects.get_or_create(
                school=invitation.school,
                user=request.user,
                role=invitation.role,
                defaults={
                    "status": SchoolMembership.Status.ACTIVE,
                    "invited_by": invitation.invited_by,
                    "invited_at": invitation.created_at,
                    "joined_at": timezone.now(),
                },
            )

            if not created:
                if membership.status == SchoolMembership.Status.SUSPENDED:
                    return Response(
                        {
                            "detail": (
                                "Your membership is suspended. "
                                "Contact the school administrator."
                            )
                        },
                        status=status.HTTP_403_FORBIDDEN,
                    )

                if membership.status == SchoolMembership.Status.REVOKED:
                    membership.status = SchoolMembership.Status.ACTIVE
                    membership.invited_by = invitation.invited_by
                    membership.joined_at = timezone.now()
                    membership.save(
                        update_fields=[
                            "status",
                            "invited_by",
                            "joined_at",
                            "updated_at",
                        ]
                    )

                elif membership.status == SchoolMembership.Status.INVITED:
                    membership.status = SchoolMembership.Status.ACTIVE
                    membership.joined_at = timezone.now()
                    membership.save(
                        update_fields=[
                            "status",
                            "joined_at",
                            "updated_at",
                        ]
                    )

            # Connect the guardian profile to the
            # authenticated parent account.
            if guardian is not None and guardian.user_id is None:
                guardian.user = request.user
                guardian.save(
                    update_fields=["user"]
                )

            # Create the employee profile after the membership
            # becomes active, because StaffProfile validates membership.
            if (
                invitation.role in employee_roles
                and staff_profile is None
            ):
                teaching_roles = (
                    SchoolMembership.Role.TEACHER,
                    SchoolMembership.Role.PRINCIPAL,
                    SchoolMembership.Role.HEADMASTER,
                    SchoolMembership.Role.HEADMISTRESS,
                    SchoolMembership.Role.HEAD_OF_SCHOOL,
                    SchoolMembership.Role.VICE_PRINCIPAL,
                )

                staff_type = (
                    StaffProfile.StaffType.TEACHING
                    if invitation.role in teaching_roles
                    else StaffProfile.StaffType.NON_TEACHING
                )

                while True:
                    staff_number = (
                        f"STF-{secrets.token_hex(5).upper()}"
                    )

                    if not StaffProfile.objects.filter(
                        school=invitation.school,
                        staff_number__iexact=staff_number,
                    ).exists():
                        break

                staff_profile = StaffProfile.objects.create(
                    school=invitation.school,
                    staff_number=staff_number,
                    first_name=request.user.first_name.strip(),
                    last_name=request.user.last_name.strip(),
                    email=request.user.email.strip(),
                    staff_type=staff_type,
                    job_title="",
                    user=request.user,
                )

            # Create a student profile after the membership
            # becomes active.
            if invitation.role == SchoolMembership.Role.STUDENT:
                from apps.students.models import Student

                student_profile = Student.objects.filter(
                    school=invitation.school,
                    user=request.user,
                ).first()

                if student_profile is None:
                    while True:
                        admission_number = (
                            f"STU-{secrets.token_hex(5).upper()}"
                        )

                        if not Student.objects.filter(
                            school=invitation.school,
                            admission_number__iexact=admission_number,
                        ).exists():
                            break

                    Student.objects.create(
                        school=invitation.school,
                        admission_number=admission_number,
                        first_name=request.user.first_name.strip(),
                        last_name=request.user.last_name.strip(),
                        email=request.user.email.strip(),
                        user=request.user,
                    )

            invitation.status = SchoolInvitation.Status.ACCEPTED
            invitation.accepted_at = timezone.now()
            invitation.save(
                update_fields=[
                    "status",
                    "accepted_at",
                    "updated_at",
                ]
            )

        return Response(
            {
                "message": "Invitation accepted successfully.",
                "school": {
                    "id": str(invitation.school_id),
                    "name": invitation.school.name,
                },
                "membership": {
                    "id": str(membership.id),
                    "role": membership.role,
                    "status": membership.status,
                },
            },
            status=status.HTTP_200_OK,
        )


class SchoolMembershipApplicationCreateView(APIView):
    """
    Allows an authenticated user to apply for a role
    in an active school.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, school_id):
        school = get_object_or_404(
            School,
            id=school_id,
            status=School.Status.ACTIVE,
        )

        serializer = SchoolMembershipApplicationCreateSerializer(
            data=request.data,
            context={
                "request": request,
                "school": school,
            },
        )

        serializer.is_valid(raise_exception=True)

        application = serializer.save(
            school=school,
            applicant=request.user,
        )

        return Response(
            {
                "message": "Your application has been submitted.",
                "application": {
                    "id": str(application.id),
                    "requested_role": application.requested_role,
                    "status": application.status,
                    "created_at": application.created_at,
                },
            },
            status=status.HTTP_201_CREATED,
        )

class ParentRegistrationView(APIView):
    """
    Creates a BaloraEdu account and submits a parent
    membership application in one database transaction.

    If application validation fails, account creation
    is rolled back.
    """

    permission_classes = [AllowAny]

    def post(self, request, school_id):
        school = get_object_or_404(
            School,
            id=school_id,
            status=School.Status.ACTIVE,
        )

        # Validate account details before creating anything.
        registration_serializer = UserRegistrationSerializer(
            data=request.data,
        )
        registration_serializer.is_valid(raise_exception=True)

        application_data = {
            "requested_role": SchoolMembership.Role.PARENT,
        }

        if "student_admission_numbers" in request.data:
            application_data["student_admission_numbers"] = (
                request.data["student_admission_numbers"]
            )

        # Account and application must succeed or fail together.
        with transaction.atomic():
            applicant = registration_serializer.save()

            application_serializer = (
                SchoolMembershipApplicationCreateSerializer(
                    data=application_data,
                    context={
                        "request": request,
                        "school": school,
                        "applicant": applicant,
                    },
                )
            )

            application_serializer.is_valid(
                raise_exception=True,
            )

            application = application_serializer.save(
                school=school,
                applicant=applicant,
            )

        return Response(
            {
                "message": (
                    "Your parent application has been submitted."
                ),
                "account": {
                    "id": str(applicant.id),
                    "email": applicant.email,
                },
                "application": {
                    "id": str(application.id),
                    "requested_role": application.requested_role,
                    "status": application.status,
                    "created_at": application.created_at,
                },
            },
            status=status.HTTP_201_CREATED,
        )

class SchoolMembershipApplicationManagementView(APIView):
    """
    Allows authorised school owners and admins to
    list, approve and reject membership applications.
    """

    permission_classes = [IsAuthenticated, HasSchoolRole]

    required_school_roles = (
        SchoolMembership.Role.SCHOOL_OWNER,
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.IT_ADMINISTRATOR,

        SchoolMembership.Role.PRINCIPAL,
        SchoolMembership.Role.HEADMASTER,
        SchoolMembership.Role.HEADMISTRESS,
        SchoolMembership.Role.HEAD_OF_SCHOOL,
        SchoolMembership.Role.VICE_PRINCIPAL,

        SchoolMembership.Role.ACCOUNTANT,
        SchoolMembership.Role.TEACHER,
        SchoolMembership.Role.STAFF,
    )

    def get(self, request, school_id):
        applications = (
            SchoolMembershipApplication.objects
            .filter(school_id=school_id)
            .select_related("applicant", "reviewed_by")
            .prefetch_related("requested_students__student")
            .order_by("-created_at")
        )

        results = []

        for application in applications:
            requested_students = [
                {
                    "id": str(link.student_id),
                    "full_name": link.student.full_name,
                    "admission_number": link.student.admission_number,
                }
                for link in application.requested_students.all()
            ]

            results.append({
                "id": str(application.id),
                "applicant": {
                    "id": str(application.applicant_id),
                    "email": application.applicant.email,
                    "first_name": application.applicant.first_name,
                    "last_name": application.applicant.last_name,
                },
                "requested_role": application.requested_role,
                "students": requested_students,
                "status": application.status,
                "review_note": application.review_note,
                "reviewed_by": (
                    application.reviewed_by.email
                    if application.reviewed_by else None
                ),
                "reviewed_at": application.reviewed_at,
                "created_at": application.created_at,
            })

        return Response(results)

    def post(self, request, school_id):
        decision = request.data.get("decision")
        application_id = request.data.get("application_id")
        review_note = request.data.get("review_note", "")

        if decision not in ("approve", "reject"):
            return Response(
                {"detail": "Decision must be 'approve' or 'reject'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not application_id:
            return Response(
                {"detail": "Application ID is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(review_note, str):
            return Response(
                {"detail": "Review note must be text."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(review_note) > 2000:
            return Response(
                {"detail": "Review note cannot exceed 2000 characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        membership = None
        staff_profile = None
        student_profile = None
        guardian = None

        with transaction.atomic():
            application = get_object_or_404(
                SchoolMembershipApplication.objects
                .select_for_update()
                .select_related("school", "applicant"),
                id=application_id,
                school_id=school_id,
            )

            if application.status != SchoolMembershipApplication.Status.PENDING:
                return Response(
                    {"detail": "This application has already been reviewed."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if application.school.status != School.Status.ACTIVE:
                return Response(
                    {"detail": "This school cannot process applications."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if decision == "approve":
                if not application.applicant.is_active:
                    return Response(
                        {"detail": "This applicant's account is inactive."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                existing_membership = SchoolMembership.objects.filter(
                    school=application.school,
                    user=application.applicant,
                    role=application.requested_role,
                ).first()

                if existing_membership:
                    return Response(
                        {
                            "detail": (
                                "A membership already exists for this "
                                "applicant and role. Resolve it before "
                                "approving this application."
                            )
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                pending_invitation = SchoolInvitation.objects.filter(
                    school=application.school,
                    email__iexact=application.applicant.email.strip(),
                    role=application.requested_role,
                    status=SchoolInvitation.Status.PENDING,
                    expires_at__gt=timezone.now(),
                ).exists()

                if pending_invitation:
                    return Response(
                        {
                            "detail": (
                                "This applicant has a pending invitation "
                                "for the requested role. Resolve the "
                                "invitation before approving."
                            )
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                # -------------------------------------------------
                # Parent application approval
                # -------------------------------------------------
                if (
                    application.requested_role
                    == SchoolMembership.Role.PARENT
                ):
                    from apps.students.models import (
                        Guardian,
                        Student,
                        StudentGuardian,
                    )

                    first_name = (
                        application.applicant.first_name or ""
                    ).strip()

                    last_name = (
                        application.applicant.last_name or ""
                    ).strip()

                    email = (
                        application.applicant.email or ""
                    ).strip().lower()

                    phone_number = (
                        getattr(
                            application.applicant,
                            "phone_number",
                            "",
                        ) or ""
                    ).strip()

                    if not first_name or not last_name:
                        return Response(
                            {
                                "detail": (
                                    "The applicant must have a first name "
                                    "and last name on their BaloraEdu "
                                    "account before approval."
                                )
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                    if not phone_number:
                        return Response(
                            {
                                "detail": (
                                    "The applicant must have a phone "
                                    "number on their BaloraEdu account "
                                    "before approval."
                                )
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                    # Retrieve the actual students submitted
                    # with this application and lock their records.
                    requested_student_ids = list(
                        application.requested_students.values_list(
                            "student_id",
                            flat=True,
                        )
                    )

                    if not requested_student_ids:
                        return Response(
                            {
                                "detail": (
                                    "This parent application has no "
                                    "associated students. The applicant "
                                    "must submit their application again."
                                )
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                    active_students = list(
                        Student.objects
                        .select_for_update()
                        .filter(
                            id__in=requested_student_ids,
                            school=application.school,
                            status=Student.Status.ACTIVE,
                        )
                    )

                    if len(active_students) != len(requested_student_ids):
                        return Response(
                            {
                                "detail": (
                                    "One or more students in this "
                                    "application are no longer active "
                                    "in this school. Review the "
                                    "application before proceeding."
                                )
                            },
                            status=status.HTTP_409_CONFLICT,
                        )

                    # Reuse an existing guardian profile only when
                    # it is already connected to this applicant.
                    guardian = (
                        Guardian.objects
                        .select_for_update()
                        .filter(
                            school=application.school,
                            user=application.applicant,
                        )
                        .first()
                    )

                    if guardian is not None:
                        if not guardian.is_active:
                            return Response(
                                {
                                    "detail": (
                                        "This applicant already has an "
                                        "inactive guardian profile in "
                                        "this school."
                                    )
                                },
                                status=status.HTTP_409_CONFLICT,
                            )

                    else:
                        # Do not attach an existing unlinked guardian
                        # merely because the email or phone matches.
                        guardian = Guardian.objects.create(
                            school=application.school,
                            first_name=first_name,
                            last_name=last_name,
                            email=email,
                            phone_number=phone_number,
                            user=application.applicant,
                            is_active=True,
                        )

                    # Link the approved parent to every student
                    # included in the application.
                    for student in active_students:
                        StudentGuardian.objects.get_or_create(
                            student=student,
                            guardian=guardian,
                            defaults={
                                "relationship": (
                                    StudentGuardian.Relationship.GUARDIAN
                                ),
                                "is_primary": False,
                                "is_emergency_contact": False,
                                "can_pickup_student": True,
                                "receives_notifications": True,
                            },
                        )

                    # Create the active parent membership.
                    membership = SchoolMembership.objects.create(
                        school=application.school,
                        user=application.applicant,
                        role=SchoolMembership.Role.PARENT,
                        status=SchoolMembership.Status.ACTIVE,
                        invited_by=None,
                        joined_at=timezone.now(),
                    )

                # -------------------------------------------------
                # Existing employee and student approval process
                # -------------------------------------------------
                else:
                    employee_roles = (
                        SchoolMembership.Role.TEACHER,
                        SchoolMembership.Role.PRINCIPAL,
                        SchoolMembership.Role.HEADMASTER,
                        SchoolMembership.Role.HEADMISTRESS,
                        SchoolMembership.Role.HEAD_OF_SCHOOL,
                        SchoolMembership.Role.VICE_PRINCIPAL,
                        SchoolMembership.Role.IT_ADMINISTRATOR,
                        SchoolMembership.Role.ACCOUNTANT,
                        SchoolMembership.Role.STAFF,
                    )

                    if application.requested_role in employee_roles:
                        from apps.staff.models import StaffProfile

                        staff_profile = StaffProfile.objects.filter(
                            school=application.school,
                            user=application.applicant,
                        ).first()

                        if staff_profile is None:
                            if (
                                not application.applicant.first_name.strip()
                                or not application.applicant.last_name.strip()
                            ):
                                return Response(
                                    {
                                        "detail": (
                                            "The applicant must have a "
                                            "first name and last name on "
                                            "their BaloraEdu account "
                                            "before approval."
                                        )
                                    },
                                    status=status.HTTP_400_BAD_REQUEST,
                                )

                    elif (
                        application.requested_role
                        == SchoolMembership.Role.STUDENT
                    ):
                        if (
                            not application.applicant.first_name.strip()
                            or not application.applicant.last_name.strip()
                        ):
                            return Response(
                                {
                                    "detail": (
                                        "The applicant must have a first name "
                                        "and last name on their BaloraEdu "
                                        "account before approval."
                                    )
                                },
                                status=status.HTTP_400_BAD_REQUEST,
                            )

                    # Create the active school membership first.
                    membership = SchoolMembership.objects.create(
                        school=application.school,
                        user=application.applicant,
                        role=application.requested_role,
                        status=SchoolMembership.Status.ACTIVE,
                        invited_by=None,
                        joined_at=timezone.now(),
                    )

                    # Automatically create the employee profile if needed.
                    if (
                        application.requested_role in employee_roles
                        and staff_profile is None
                    ):
                        teaching_roles = (
                            SchoolMembership.Role.TEACHER,
                            SchoolMembership.Role.PRINCIPAL,
                            SchoolMembership.Role.HEADMASTER,
                            SchoolMembership.Role.HEADMISTRESS,
                            SchoolMembership.Role.HEAD_OF_SCHOOL,
                            SchoolMembership.Role.VICE_PRINCIPAL,
                        )

                        staff_type = (
                            StaffProfile.StaffType.TEACHING
                            if application.requested_role in teaching_roles
                            else StaffProfile.StaffType.NON_TEACHING
                        )

                        while True:
                            staff_number = (
                                f"STF-{secrets.token_hex(5).upper()}"
                            )

                            if not StaffProfile.objects.filter(
                                school=application.school,
                                staff_number__iexact=staff_number,
                            ).exists():
                                break

                        staff_profile = StaffProfile.objects.create(
                            school=application.school,
                            staff_number=staff_number,
                            first_name=application.applicant.first_name.strip(),
                            last_name=application.applicant.last_name.strip(),
                            email=application.applicant.email.strip(),
                            staff_type=staff_type,
                            job_title="",
                            user=application.applicant,
                        )

                    # Automatically create a student profile when approved.
                    if (
                        application.requested_role
                        == SchoolMembership.Role.STUDENT
                    ):
                        from apps.students.models import Student

                        while True:
                            admission_number = (
                                f"STU-{secrets.token_hex(5).upper()}"
                            )

                            if not Student.objects.filter(
                                school=application.school,
                                admission_number__iexact=admission_number,
                            ).exists():
                                break

                        student_profile = Student.objects.create(
                            school=application.school,
                            admission_number=admission_number,
                            first_name=application.applicant.first_name.strip(),
                            last_name=application.applicant.last_name.strip(),
                            email=application.applicant.email.strip(),
                            user=application.applicant,
                        )

                application.status = (
                    SchoolMembershipApplication.Status.APPROVED
                )

            else:
                application.status = (
                    SchoolMembershipApplication.Status.REJECTED
                )

            application.reviewed_by = request.user
            application.reviewed_at = timezone.now()
            application.review_note = review_note.strip()

            application.save(
                update_fields=[
                    "status",
                    "reviewed_by",
                    "reviewed_at",
                    "review_note",
                    "updated_at",
                ]
            )

        return Response(
            {
                "message": (
                    "Application approved successfully."
                    if decision == "approve"
                    else "Application rejected successfully."
                ),
                "application": {
                    "id": str(application.id),
                    "status": application.status,
                    "requested_role": application.requested_role,
                },
                "membership": (
                    {
                        "id": str(membership.id),
                        "role": membership.role,
                        "status": membership.status,
                    }
                    if membership else None
                ),
                "guardian": (
                    {
                        "id": str(guardian.id),
                        "first_name": guardian.first_name,
                        "last_name": guardian.last_name,
                    }
                    if guardian else None
                ),
                "staff_profile": (
                    {
                        "id": str(staff_profile.id),
                        "staff_number": staff_profile.staff_number,
                        "job_title": staff_profile.job_title,
                    }
                    if staff_profile else None
                ),
                "student_profile": (
                    {
                        "id": str(student_profile.id),
                        "admission_number": student_profile.admission_number,
                    }
                    if student_profile else None
                ),
            },
            status=status.HTTP_200_OK,
        )



class MySchoolMembershipApplicationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        applications = (
            SchoolMembershipApplication.objects
            .filter(applicant=request.user)
            .select_related("school")
            .order_by("-created_at")
        )

        serializer = MySchoolMembershipApplicationSerializer(
            applications,
            many=True,
        )

        return Response(serializer.data, status=status.HTTP_200_OK)


class PublicSchoolDetailView(APIView):
    """
    Public endpoint for retrieving an active school's
    basic information using its current or previous slug.
    """

    permission_classes = [AllowAny]

    def get(self, request, slug):
        school = School.objects.filter(
            status=School.Status.ACTIVE,
            slug=slug,
        ).first()

        if school is None:
            alias = SchoolSlugAlias.objects.select_related(
                "school"
            ).filter(
                slug=slug,
                school__status=School.Status.ACTIVE,
            ).first()

            if alias is not None:
                school = alias.school

        if school is None:
            return Response(
                {"detail": "School not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = PublicSchoolSerializer(
            school,
            context={"request": request},
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )