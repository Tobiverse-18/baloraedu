
from rest_framework import serializers

from .models import (
    AcademicSession,
    AcademicTerm,
    ClassLevel,
    SchoolClass,
)


class AcademicSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicSession
        fields = [
            "id",
            "name",
            "start_date",
            "end_date",
            "is_current",
        ]
        read_only_fields = ["id"]


class AcademicTermSerializer(serializers.ModelSerializer):
    session_name = serializers.CharField(
        source="session.name",
        read_only=True,
    )

    session = serializers.PrimaryKeyRelatedField(
        queryset=AcademicSession.objects.none(),
    )

    class Meta:
        model = AcademicTerm
        fields = [
            "id",
            "session",
            "session_name",
            "name",
            "term_number",
            "start_date",
            "end_date",
            "is_current",
        ]
        read_only_fields = ["id", "session_name"]

    def get_fields(self):
        fields = super().get_fields()
        school = self.context.get("school")

        if school:
            fields["session"].queryset = AcademicSession.objects.filter(
                school=school,
            )

        return fields


class ClassLevelSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClassLevel
        fields = [
            "id",
            "name",
            "category",
            "display_order",
            "is_active",
        ]
        read_only_fields = ["id"]


class SchoolClassSerializer(serializers.ModelSerializer):
    class_level_name = serializers.CharField(
        source="class_level.name",
        read_only=True,
    )
    full_name = serializers.CharField(read_only=True)

    class_level = serializers.PrimaryKeyRelatedField(
        queryset=ClassLevel.objects.none(),
    )

    class Meta:
        model = SchoolClass
        fields = [
            "id",
            "class_level",
            "class_level_name",
            "section_name",
            "full_name",
            "capacity",
            "is_active",
        ]
        read_only_fields = [
            "id",
            "class_level_name",
            "full_name",
        ]

    def get_fields(self):
        fields = super().get_fields()
        school = self.context.get("school")

        if school:
            fields["class_level"].queryset = ClassLevel.objects.filter(
                school=school,
            )

        return fields
