
from datetime import date

from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.schools.models import School, SchoolMembership
from apps.schools.permissions import HasSchoolPermission

from apps.school_calendar.models import SchoolCalendarEvent
from apps.school_calendar.serializers import (
    SchoolCalendarEventSerializer,
)
from apps.school_calendar.services import get_school_day_status


MANAGEMENT_ROLES = {
    SchoolMembership.Role.SCHOOL_OWNER,
    SchoolMembership.Role.SCHOOL_ADMIN,
    SchoolMembership.Role.HEADMASTER,
    SchoolMembership.Role.HEADMISTRESS,
    SchoolMembership.Role.HEAD_OF_SCHOOL,
    SchoolMembership.Role.PRINCIPAL,
    SchoolMembership.Role.VICE_PRINCIPAL,
    SchoolMembership.Role.IT_ADMINISTRATOR,
}

class SchoolCalendarBaseView:
    permission_classes = [IsAuthenticated, HasSchoolPermission]

    def get_school(self):
        return get_object_or_404(
            School,
            id=self.kwargs["school_id"],
            status=School.Status.ACTIVE,
        )

    def get_membership(self, school):
        membership = getattr(
            self.request,
            "school_membership",
            None,
        )

        if (
            membership is None
            or membership.school_id != school.id
            or membership.user_id != self.request.user.id
            or membership.status != SchoolMembership.Status.ACTIVE
        ):
            raise PermissionDenied(
                "You do not have an active membership in this school."
            )

        return membership

    def check_management_role(self, membership):
        if membership.role not in MANAGEMENT_ROLES:
            raise PermissionDenied(
                "Only School Owners, School Admins and Principals "
                "can manage the school calendar."
            )


class SchoolCalendarListCreateView(
    SchoolCalendarBaseView,
    generics.ListCreateAPIView,
):
    serializer_class = SchoolCalendarEventSerializer
    required_school_permission = "calendar.view"

    def get_queryset(self):
        school = self.get_school()
        self.get_membership(school)

        queryset = SchoolCalendarEvent.objects.filter(
            school=school,
        ).select_related(
            "created_by",
            "updated_by",
        )

        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        event_type = self.request.query_params.get("event_type")

        if start_date:
            queryset = queryset.filter(end_date__gte=start_date)

        if end_date:
            queryset = queryset.filter(start_date__lte=end_date)

        if event_type:
            queryset = queryset.filter(event_type=event_type)

        return queryset

    def get_permissions(self):
        if self.request.method == "POST":
            self.required_school_permission = "calendar.manage"

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        school = self.get_school()
        membership = self.get_membership(school)

        self.check_management_role(membership)

        serializer = self.get_serializer(
            data=request.data,
            context={
                **self.get_serializer_context(),
                "school": school,
            },
        )

        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            event = serializer.save(
                school=school,
                created_by=request.user,
                updated_by=request.user,
            )

        return Response(
            self.get_serializer(event).data,
            status=status.HTTP_201_CREATED,
        )


class SchoolCalendarDetailView(
    SchoolCalendarBaseView,
    generics.RetrieveUpdateDestroyAPIView,
):
    serializer_class = SchoolCalendarEventSerializer
    lookup_field = "id"
    lookup_url_kwarg = "event_id"
    required_school_permission = "calendar.view"

    def get_queryset(self):
        school = self.get_school()
        self.get_membership(school)

        return SchoolCalendarEvent.objects.filter(
            school=school,
        ).select_related(
            "created_by",
            "updated_by",
        )

    def get_permissions(self):
        if self.request.method in ["PUT", "PATCH", "DELETE"]:
            self.required_school_permission = "calendar.manage"

        return super().get_permissions()

    def check_management_access(self):
        school = self.get_school()
        membership = self.get_membership(school)
        self.check_management_role(membership)

    def update(self, request, *args, **kwargs):
        self.check_management_access()

        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=partial,
            context={
                **self.get_serializer_context(),
                "school": instance.school,
            },
        )

        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            event = serializer.save(updated_by=request.user)

        return Response(self.get_serializer(event).data)

    def destroy(self, request, *args, **kwargs):
        self.check_management_access()

        instance = self.get_object()
        instance.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class SchoolCalendarDayStatusView(
    SchoolCalendarBaseView,
    APIView,
):
    required_school_permission = "calendar.view"

    def get(self, request, school_id):
        school = self.get_school()
        self.get_membership(school)

        date_value = request.query_params.get("date")

        if not date_value:
            raise ValidationError({
                "date": "A date is required in YYYY-MM-DD format."
            })

        try:
            target_date = date.fromisoformat(date_value)
        except ValueError:
            raise ValidationError({
                "date": "Invalid date. Use YYYY-MM-DD format."
            })

        result = get_school_day_status(school, target_date)

        return Response(result)
