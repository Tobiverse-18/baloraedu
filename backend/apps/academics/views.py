
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission, IsAuthenticated

from apps.schools.models import School
from apps.schools.permissions import HasSchoolPermission
from apps.schools.permission_registry import SchoolPermissions

from .models import (
    AcademicSession,
    AcademicTerm,
    ClassLevel,
    SchoolClass,
)
from .serializers import (
    AcademicSessionSerializer,
    AcademicTermSerializer,
    ClassLevelSerializer,
    SchoolClassSerializer,
)


class HasAcademicViewPermission(BasePermission):
    message = "You do not have permission to view academic records."

    def has_permission(self, request, view):
        view.required_school_permission = SchoolPermissions.ACADEMICS_VIEW
        return HasSchoolPermission().has_permission(request, view)


class HasAcademicManagePermission(BasePermission):
    message = "You do not have permission to manage academic records."

    def has_permission(self, request, view):
        view.required_school_permission = SchoolPermissions.ACADEMICS_MANAGE
        return HasSchoolPermission().has_permission(request, view)


class AcademicSchoolQuerysetMixin:
    def get_school(self):
        return get_object_or_404(
            School,
            id=self.kwargs["school_id"],
            status=School.Status.ACTIVE,
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["school"] = self.get_school()
        return context

    def save_serializer(self, serializer, **kwargs):
        try:
            return serializer.save(**kwargs)
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", None)
            if detail is None:
                detail = exc.messages
            raise ValidationError(detail)
        except IntegrityError:
            raise ValidationError({
                "detail": (
                    "This academic record conflicts with an existing "
                    "record. Please refresh and try again."
                )
            })


class AcademicSessionListCreateView(
    AcademicSchoolQuerysetMixin,
    generics.ListCreateAPIView,
):
    serializer_class = AcademicSessionSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), HasAcademicManagePermission()]
        return [IsAuthenticated(), HasAcademicViewPermission()]

    def get_queryset(self):
        return AcademicSession.objects.filter(
            school=self.get_school(),
        ).order_by("-start_date")

    def perform_create(self, serializer):
        self.save_serializer(serializer, school=self.get_school())


class AcademicSessionDetailView(
    AcademicSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    serializer_class = AcademicSessionSerializer
    lookup_field = "id"
    lookup_url_kwarg = "session_id"

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH"):
            return [IsAuthenticated(), HasAcademicManagePermission()]
        return [IsAuthenticated(), HasAcademicViewPermission()]

    def get_queryset(self):
        return AcademicSession.objects.filter(
            school=self.get_school(),
        )

    def perform_update(self, serializer):
        self.save_serializer(serializer)


class AcademicTermListCreateView(
    AcademicSchoolQuerysetMixin,
    generics.ListCreateAPIView,
):
    serializer_class = AcademicTermSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), HasAcademicManagePermission()]
        return [IsAuthenticated(), HasAcademicViewPermission()]

    def get_queryset(self):
        return AcademicTerm.objects.filter(
            session__school=self.get_school(),
        ).select_related("session").order_by(
            "session__start_date",
            "term_number",
        )

    def perform_create(self, serializer):
        self.save_serializer(serializer)


class AcademicTermDetailView(
    AcademicSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    serializer_class = AcademicTermSerializer
    lookup_field = "id"
    lookup_url_kwarg = "term_id"

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH"):
            return [IsAuthenticated(), HasAcademicManagePermission()]
        return [IsAuthenticated(), HasAcademicViewPermission()]

    def get_queryset(self):
        return AcademicTerm.objects.filter(
            session__school=self.get_school(),
        ).select_related("session")

    def perform_update(self, serializer):
        self.save_serializer(serializer)


class ClassLevelListCreateView(
    AcademicSchoolQuerysetMixin,
    generics.ListCreateAPIView,
):
    serializer_class = ClassLevelSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), HasAcademicManagePermission()]
        return [IsAuthenticated(), HasAcademicViewPermission()]

    def get_queryset(self):
        return ClassLevel.objects.filter(
            school=self.get_school(),
        ).order_by("display_order", "name")

    def perform_create(self, serializer):
        self.save_serializer(serializer, school=self.get_school())


class ClassLevelDetailView(
    AcademicSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    serializer_class = ClassLevelSerializer
    lookup_field = "id"
    lookup_url_kwarg = "class_level_id"

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH"):
            return [IsAuthenticated(), HasAcademicManagePermission()]
        return [IsAuthenticated(), HasAcademicViewPermission()]

    def get_queryset(self):
        return ClassLevel.objects.filter(
            school=self.get_school(),
        )

    def perform_update(self, serializer):
        self.save_serializer(serializer)


class SchoolClassListCreateView(
    AcademicSchoolQuerysetMixin,
    generics.ListCreateAPIView,
):
    serializer_class = SchoolClassSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), HasAcademicManagePermission()]
        return [IsAuthenticated(), HasAcademicViewPermission()]

    def get_queryset(self):
        return SchoolClass.objects.filter(
            school=self.get_school(),
        ).select_related("class_level").order_by(
            "class_level__display_order",
            "section_name",
        )

    def perform_create(self, serializer):
        self.save_serializer(serializer, school=self.get_school())


class SchoolClassDetailView(
    AcademicSchoolQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    serializer_class = SchoolClassSerializer
    lookup_field = "id"
    lookup_url_kwarg = "class_id"

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH"):
            return [IsAuthenticated(), HasAcademicManagePermission()]
        return [IsAuthenticated(), HasAcademicViewPermission()]

    def get_queryset(self):
        return SchoolClass.objects.filter(
            school=self.get_school(),
        ).select_related("class_level")

    def perform_update(self, serializer):
        self.save_serializer(serializer)
