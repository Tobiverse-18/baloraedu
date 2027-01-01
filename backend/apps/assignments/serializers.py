from rest_framework import serializers

from apps.academics.models import ClassLevel
from apps.assignments.models import Assignment


class AssignmentSerializer(serializers.ModelSerializer):
    class_level_name = serializers.CharField(
        source="class_level.name",
        read_only=True,
    )

    class_level = serializers.PrimaryKeyRelatedField(
        queryset=ClassLevel.objects.none(),
    )

    created_by = serializers.PrimaryKeyRelatedField(
        read_only=True,
    )

    class Meta:
        model = Assignment
        fields = [
            "id",
            "class_level",
            "class_level_name",
            "image",
            "created_by",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        school = self.context.get("school")

        if school:
            self.fields["class_level"].queryset = (
                ClassLevel.objects.filter(
                    school=school,
                    is_active=True,
                )
            )

    def validate_class_level(self, class_level):
        school = self.context.get("school")

        if school and class_level.school_id != school.id:
            raise serializers.ValidationError(
                "This class level does not belong to this school."
            )

        if not class_level.is_active:
            raise serializers.ValidationError(
                "Assignments cannot be created for an inactive class level."
            )

        return class_level