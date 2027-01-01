
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from django.db import transaction

from apps.schools.models import School, SchoolMembership
from apps.students.models import Guardian
from apps.students.permissions import HasGuardianPermission
from apps.students.serializers import (
    GuardianSerializer,
    ParentGuardianSerializer,
    ParentSelfProfileSerializer,
)
from rest_framework.permissions import IsAuthenticated
from apps.schools.permissions import IsActiveSchoolMember

class GuardianQuerysetMixin:
    """
    Provides school-scoped guardian access.

    Parents can only see their own guardian profile.
    Other authorised roles can see guardians belonging
    to the requested school.
    """

    permission_classes = [HasGuardianPermission]

    def get_school(self):
        return get_object_or_404(
            School,
            pk=self.kwargs["school_id"],
            status=School.Status.ACTIVE,
        )

    def get_membership(self):
        if not hasattr(self, "_guardian_membership"):
            membership = getattr(
                self.request,
                "school_membership",
                None,
            )

            if (
                membership is None
                or str(membership.school_id) != str(self.kwargs["school_id"])
                or membership.user_id != self.request.user.id
                or membership.status != SchoolMembership.Status.ACTIVE
            ):
                raise PermissionDenied(
                    "You do not have an active selected membership in this school."
                )

            self._guardian_membership = membership

        return self._guardian_membership

    def get_queryset(self):
        membership = self.get_membership()

        queryset = Guardian.objects.filter(
            school_id=self.kwargs["school_id"],
        ).select_related("school", "user")

        if membership.role == SchoolMembership.Role.PARENT:
            return queryset.filter(
                user=self.request.user,
                is_active=True,
            )

        return queryset

    def get_serializer_class(self):
        membership = self.get_membership()

        if membership.role == SchoolMembership.Role.PARENT:
            return ParentGuardianSerializer

        return GuardianSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

class ParentSelfProfileView(
    GuardianQuerysetMixin,
    generics.GenericAPIView,
):
    """
    Allows a parent to view and update only their own
    permitted guardian profile information.
    """

    permission_classes = [
        IsAuthenticated,
        IsActiveSchoolMember,
    ]

    serializer_class = ParentSelfProfileSerializer

    def get_serializer_class(self):
        return ParentSelfProfileSerializer

    def get_object(self):
        membership = self.get_membership()

        if membership.role != SchoolMembership.Role.PARENT:
            raise PermissionDenied(
                "This profile endpoint is only available to parents."
            )

        return get_object_or_404(
            Guardian,
            school=self.get_school(),
            user=self.request.user,
            is_active=True,
        )

    def get(self, request, *args, **kwargs):
        guardian = self.get_object()
        serializer = self.get_serializer(guardian)
        return Response(serializer.data)

    def patch(self, request, *args, **kwargs):
        guardian = self.get_object()

        serializer = self.get_serializer(
            guardian,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)

        serializer.save()

        return Response(serializer.data)

class GuardianListCreateView(
    GuardianQuerysetMixin,
    generics.ListCreateAPIView,
):
    """
    GET:
        List guardians visible to the authenticated member.

    POST:
        Create a guardian. Requires guardians.manage.
    """

    def perform_create(self, serializer):
        school = self.get_school()
        serializer.save(school=school)


class GuardianDetailView(
    GuardianQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    """
    GET:
        Retrieve a guardian visible to the authenticated member.

    PUT/PATCH:
        Update a guardian. Requires guardians.manage.

    DELETE:
        Not supported.
    """

    lookup_field = "pk"
    lookup_url_kwarg = "guardian_id"

    @transaction.atomic
    def perform_update(self, serializer):
        guardian = serializer.instance
        was_active = guardian.is_active

        serializer.save(school=self.get_school())

        guardian.refresh_from_db()

        # Deactivation: suspend an active parent membership.
        if was_active and not guardian.is_active and guardian.user_id:
            membership = (
                SchoolMembership.objects
                .select_for_update()
                .filter(
                    school_id=guardian.school_id,
                    user_id=guardian.user_id,
                    role=SchoolMembership.Role.PARENT,
                )
                .first()
            )

            if (
                membership
                and membership.status == SchoolMembership.Status.ACTIVE
            ):
                membership.status = SchoolMembership.Status.SUSPENDED
                membership.save(update_fields=["status", "updated_at"])

                guardian.membership_suspended_by_guardian = True
                guardian.save(
                    update_fields=[
                        "membership_suspended_by_guardian",
                        "updated_at",
                    ]
                )

        # Restoration: reactivate only a membership suspended by
        # this Guardian deactivation process.
        elif not was_active and guardian.is_active:
            if guardian.membership_suspended_by_guardian:
                membership = (
                    SchoolMembership.objects
                    .select_for_update()
                    .filter(
                        school_id=guardian.school_id,
                        user_id=guardian.user_id,
                        role=SchoolMembership.Role.PARENT,
                    )
                    .first()
                )

                if (
                    membership
                    and membership.status == SchoolMembership.Status.SUSPENDED
                ):
                    membership.status = SchoolMembership.Status.ACTIVE
                    membership.save(
                        update_fields=["status", "updated_at"]
                    )

                guardian.membership_suspended_by_guardian = False
                guardian.save(
                    update_fields=[
                        "membership_suspended_by_guardian",
                        "updated_at",
                    ]
                )