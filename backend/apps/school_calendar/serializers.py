
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers

from apps.school_calendar.models import SchoolCalendarEvent


class SchoolCalendarEventSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = SchoolCalendarEvent
        fields = [
            "id",
            "school",
            "title",
            "description",
            "event_type",
            "start_date",
            "end_date",
            "attendance_rule",
            "is_active",
            "created_by",
            "updated_by",
            "created_by_name",
            "updated_by_name",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "school",
            "created_by",
            "updated_by",
            "created_by_name",
            "updated_by_name",
            "created_at",
            "updated_at",
        ]

    def get_created_by_name(self, obj):
        if not obj.created_by:
            return None

        return obj.created_by.full_name or obj.created_by.email

    def get_updated_by_name(self, obj):
        if not obj.updated_by:
            return None

        return obj.updated_by.full_name or obj.updated_by.email

    def validate(self, attrs):
        instance = self.instance

        event_type = attrs.get(
            "event_type",
            instance.event_type if instance else None,
        )

        attendance_rule = attrs.get(
            "attendance_rule",
            instance.attendance_rule if instance else None,
        )

        start_date = attrs.get(
            "start_date",
            instance.start_date if instance else None,
        )

        end_date = attrs.get(
            "end_date",
            instance.end_date if instance else None,
        )

        closed_types = SchoolCalendarEvent.CLOSED_EVENT_TYPES

        if event_type in closed_types:
            if attendance_rule != SchoolCalendarEvent.AttendanceRule.CLOSED:
                raise serializers.ValidationError({
                    "attendance_rule": (
                        "Holidays, breaks, vacations and closures "
                        "must not require attendance."
                    )
                })

        if event_type in {
            SchoolCalendarEvent.EventType.EXAM,
            SchoolCalendarEvent.EventType.SPECIAL_SCHOOL_DAY,
        }:
            if attendance_rule != SchoolCalendarEvent.AttendanceRule.REQUIRED:
                raise serializers.ValidationError({
                    "attendance_rule": (
                        "Examination days and special school days "
                        "must require attendance."
                    )
                })

        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError({
                "end_date": "End date cannot be earlier than start date."
            })

        if start_date and end_date:
            school = (
                instance.school
                if instance
                else self.context.get("school")
            )

            if school:
                overlapping = SchoolCalendarEvent.objects.filter(
                    school=school,
                    is_active=True,
                    start_date__lte=end_date,
                    end_date__gte=start_date,
                )

                if instance:
                    overlapping = overlapping.exclude(pk=instance.pk)

                if overlapping.exists():
                    raise serializers.ValidationError({
                        "start_date": (
                            "This event overlaps another active "
                            "calendar event for this school."
                        )
                    })

        return attrs

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                exc.message_dict
                if hasattr(exc, "message_dict")
                else exc.messages
            )

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                exc.message_dict
                if hasattr(exc, "message_dict")
                else exc.messages
            )


class SchoolCalendarDayStatusSerializer(serializers.Serializer):
    date = serializers.DateField()
    weekday = serializers.CharField()
    is_instructional_day = serializers.BooleanField()
    can_mark_attendance = serializers.BooleanField()
    reason = serializers.CharField()
    event = serializers.DictField(required=False, allow_null=True)
