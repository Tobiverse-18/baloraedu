from rest_framework import serializers

from .models import (
    SchoolSubscription,
    SubscriptionEvent,
    SubscriptionPlan,
    SubscriptionSettings,
)


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = [
            "id",
            "name",
            "code",
            "description",
            "price_amount",
            "currency",
            "billing_interval",
            "student_limit",
            "is_active",
            "display_order",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
        ]


class SubscriptionSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionSettings
        fields = [
            "id",
            "trial_enabled",
            "trial_duration_days",
            "automatically_start_trial",
            "grace_period_days",
            "allow_access_during_grace_period",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "updated_by",
            "created_at",
            "updated_at",
        ]


class SchoolSubscriptionSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(
        source="school.name",
        read_only=True,
    )

    plan = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = SchoolSubscription
        fields = [
            "id",
            "school",
            "school_name",
            "plan",
            "plan_name_snapshot",
            "billing_interval_snapshot",
            "status",
            "price_amount",
            "currency",
            "student_limit",
            "trial_started_at",
            "trial_ends_at",
            "started_at",
            "current_period_start",
            "current_period_end",
            "grace_period_ends_at",
            "cancel_at_period_end",
            "canceled_at",
            "suspended_at",
            "suspension_reason",
            "ended_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class SubscriptionEventSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(
        source="actor.email",
        read_only=True,
    )

    class Meta:
        model = SubscriptionEvent
        fields = [
            "id",
            "school",
            "subscription",
            "event_type",
            "description",
            "metadata",
            "actor",
            "actor_email",
            "created_at",
        ]
        read_only_fields = fields