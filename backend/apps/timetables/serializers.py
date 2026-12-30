
import copy

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404

from rest_framework import serializers

from apps.academics.models import AcademicTerm, SchoolClass
from apps.schools.models import School

from .models import (
    TimetablePeriod,
    Classroom,
    Timetable,
    TimetableEntry,
)


def raise_serializer_validation_error(exc):
    """
    Convert Django model validation errors into DRF validation errors.
    """
    if hasattr(exc, "message_dict"):
        raise serializers.ValidationError(exc.message_dict)

    raise serializers.ValidationError(exc.messages)


class SchoolScopedSerializer(serializers.ModelSerializer):
    """
    Base serializer for timetable resources belonging to a school.
    """

    def get_school(self):
        view = self.context.get("view")

        if view is None:
            raise serializers.ValidationError(
                "School context is required."
            )

        school_id = view.kwargs.get("school_id")

        if not school_id:
            raise serializers.ValidationError(
                "School ID is required."
            )

        return get_object_or_404(
            School,
            id=school_id,
        )


class TimetablePeriodSerializer(SchoolScopedSerializer):

    class Meta:
        model = TimetablePeriod
        fields = (
            "id",
            "name",
            "period_type",
            "start_time",
            "end_time",
            "order",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        instance = self.instance

        values = {
            "name": attrs.get(
                "name",
                instance.name if instance else None,
            ),
            "period_type": attrs.get(
                "period_type",
                instance.period_type if instance else None,
            ),
            "start_time": attrs.get(
                "start_time",
                instance.start_time if instance else None,
            ),
            "end_time": attrs.get(
                "end_time",
                instance.end_time if instance else None,
            ),
            "order": attrs.get(
                "order",
                instance.order if instance else None,
            ),
            "is_active": attrs.get(
                "is_active",
                instance.is_active if instance else True,
            ),
        }

        if instance:
            candidate = copy.copy(instance)
        else:
            candidate = TimetablePeriod()

        candidate.school = self.get_school()

        for field, value in values.items():
            setattr(candidate, field, value)

        try:
            candidate.full_clean()
        except DjangoValidationError as exc:
            raise_serializer_validation_error(exc)

        return attrs


class ClassroomSerializer(SchoolScopedSerializer):

    class Meta:
        model = Classroom
        fields = (
            "id",
            "name",
            "location",
            "capacity",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        instance = self.instance

        values = {
            "name": attrs.get(
                "name",
                instance.name if instance else None,
            ),
            "location": attrs.get(
                "location",
                instance.location if instance else "",
            ),
            "capacity": attrs.get(
                "capacity",
                instance.capacity if instance else None,
            ),
            "description": attrs.get(
                "description",
                instance.description if instance else "",
            ),
            "is_active": attrs.get(
                "is_active",
                instance.is_active if instance else True,
            ),
        }

        if instance:
            candidate = copy.copy(instance)
        else:
            candidate = Classroom()

        candidate.school = self.get_school()

        for field, value in values.items():
            setattr(candidate, field, value)

        try:
            candidate.full_clean()
        except DjangoValidationError as exc:
            raise_serializer_validation_error(exc)

        return attrs


class TimetableEntrySerializer(serializers.ModelSerializer):

    period_name = serializers.CharField(
        source="period.name",
        read_only=True,
    )

    period_start_time = serializers.TimeField(
        source="period.start_time",
        read_only=True,
    )

    period_end_time = serializers.TimeField(
        source="period.end_time",
        read_only=True,
    )

    classroom_name = serializers.CharField(
        source="classroom.name",
        read_only=True,
        allow_null=True,
    )

    subject_name = serializers.CharField(
        max_length=150,
        required=True,
        allow_blank=False,
        trim_whitespace=True,
    )

    period = serializers.PrimaryKeyRelatedField(
        queryset=TimetablePeriod.objects.none(),
    )

    classroom = serializers.PrimaryKeyRelatedField(
        queryset=Classroom.objects.none(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = TimetableEntry
        fields = (
            "id",
            "weekday",
            "subject_name",
            "period",
            "period_name",
            "period_start_time",
            "period_end_time",
            "classroom",
            "classroom_name",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "period_name",
            "period_start_time",
            "period_end_time",
            "classroom_name",
            "created_at",
            "updated_at",
        )

    def get_fields(self):
        fields = super().get_fields()

        view = self.context.get("view")

        if view is None:
            return fields

        school_id = view.kwargs.get("school_id")

        if not school_id:
            return fields

        fields["period"].queryset = (
            TimetablePeriod.objects.filter(
                school_id=school_id,
            )
        )

        fields["classroom"].queryset = (
            Classroom.objects.filter(
                school_id=school_id,
            )
        )

        return fields

    def validate(self, attrs):
        timetable = self.context.get("timetable")

        if timetable is None:
            raise serializers.ValidationError(
                "Timetable context is required."
            )

        instance = self.instance

        values = {
            "weekday": attrs.get(
                "weekday",
                instance.weekday if instance else None,
            ),
            "subject_name": attrs.get(
                "subject_name",
                instance.subject_name if instance else "",
            ),
            "period": attrs.get(
                "period",
                instance.period if instance else None,
            ),
            "classroom": attrs.get(
                "classroom",
                instance.classroom if instance else None,
            ),
        }

        candidate = TimetableEntry(
            timetable=timetable,
            **values,
        )

        if instance:
            candidate.pk = instance.pk

        try:
            candidate.full_clean(exclude=["id"])
        except DjangoValidationError as exc:
            raise_serializer_validation_error(exc)

        return attrs


class TimetableSerializer(serializers.ModelSerializer):

    class_name = serializers.CharField(
        source="school_class.full_name",
        read_only=True,
    )

    term_name = serializers.CharField(
        source="term.name",
        read_only=True,
    )

    session_name = serializers.CharField(
        source="term.session.name",
        read_only=True,
    )

    entries = TimetableEntrySerializer(
        many=True,
        read_only=True,
    )

    school_class = serializers.PrimaryKeyRelatedField(
        queryset=SchoolClass.objects.none(),
    )

    term = serializers.PrimaryKeyRelatedField(
        queryset=AcademicTerm.objects.none(),
    )

    class Meta:
        model = Timetable
        fields = (
            "id",
            "school_class",
            "class_name",
            "term",
            "term_name",
            "session_name",
            "status",
            "published_at",
            "entries",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "published_at",
            "entries",
            "created_at",
            "updated_at",
        )

    def get_fields(self):
        fields = super().get_fields()

        view = self.context.get("view")

        if view is None:
            return fields

        school_id = view.kwargs.get("school_id")

        if not school_id:
            return fields

        fields["school_class"].queryset = (
            SchoolClass.objects.filter(
                school_id=school_id,
            ).select_related(
                "class_level",
            )
        )

        fields["term"].queryset = (
            AcademicTerm.objects.filter(
                session__school_id=school_id,
            ).select_related(
                "session",
            )
        )

        return fields

    def validate(self, attrs):
        school = get_object_or_404(
            School,
            id=self.context["view"].kwargs["school_id"],
        )

        school_class = attrs.get(
            "school_class",
            self.instance.school_class if self.instance else None,
        )

        term = attrs.get(
            "term",
            self.instance.term if self.instance else None,
        )

        if school_class is None or term is None:
            raise serializers.ValidationError(
                "Both class and academic term are required."
            )

        if school_class.school_id != school.id:
            raise serializers.ValidationError({
                "school_class": (
                    "This class does not belong to this school."
                )
            })

        if term.session.school_id != school.id:
            raise serializers.ValidationError({
                "term": (
                    "This academic term does not belong to this school."
                )
            })

        candidate = Timetable(
            school=school,
            school_class=school_class,
            term=term,
            status=(
                self.instance.status
                if self.instance
                else Timetable.Status.DRAFT
            ),
        )

        if self.instance:
            candidate.pk = self.instance.pk

        try:
            candidate.full_clean()
        except DjangoValidationError as exc:
            raise_serializer_validation_error(exc)

        return attrs
