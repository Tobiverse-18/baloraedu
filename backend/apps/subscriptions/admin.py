from django.contrib import admin

from .models import (
    SchoolSubscription,
    SubscriptionEvent,
    SubscriptionPlan,
    SubscriptionSettings,
)


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "code",
        "price_amount",
        "currency",
        "billing_interval",
        "student_limit",
        "is_active",
        "display_order",
    )

    list_filter = (
        "is_active",
        "billing_interval",
        "currency",
    )

    search_fields = (
        "name",
        "code",
        "description",
    )

    ordering = ("display_order", "name")

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (
            "Plan Information",
            {
                "fields": (
                    "name",
                    "code",
                    "description",
                )
            },
        ),
        (
            "Pricing and Limits",
            {
                "fields": (
                    "price_amount",
                    "currency",
                    "billing_interval",
                    "student_limit",
                )
            },
        ),
        (
            "Display and Availability",
            {
                "fields": (
                    "is_active",
                    "display_order",
                )
            },
        ),
        (
            "System Information",
            {
                "fields": (
                    "id",
                    "created_at",
                    "updated_at",
                ),
                "classes": ("collapse",),
            },
        ),
    )


@admin.register(SubscriptionSettings)
class SubscriptionSettingsAdmin(admin.ModelAdmin):
    list_display = (
        "trial_enabled",
        "trial_duration_days",
        "automatically_start_trial",
        "grace_period_days",
        "allow_access_during_grace_period",
        "updated_at",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (
            "Free Trial Configuration",
            {
                "fields": (
                    "trial_enabled",
                    "trial_duration_days",
                    "automatically_start_trial",
                )
            },
        ),
        (
            "Grace Period Configuration",
            {
                "fields": (
                    "grace_period_days",
                    "allow_access_during_grace_period",
                )
            },
        ),
        (
            "System Information",
            {
                "fields": (
                    "updated_by",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    def has_add_permission(self, request):
        return not SubscriptionSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(SchoolSubscription)
class SchoolSubscriptionAdmin(admin.ModelAdmin):
    list_display = (
        "school",
        "plan_name_snapshot",
        "status",
        "price_amount",
        "currency",
        "student_limit",
        "current_period_end",
        "created_at",
    )

    list_filter = (
        "status",
        "billing_interval_snapshot",
        "currency",
    )

    search_fields = (
        "school__name",
        "plan_name_snapshot",
    )

    ordering = ("-created_at",)

    readonly_fields = (
        "id",
        "school",
        "plan",
        "status",
        "plan_name_snapshot",
        "billing_interval_snapshot",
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
        "created_by",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SubscriptionEvent)
class SubscriptionEventAdmin(admin.ModelAdmin):
    list_display = (
        "school",
        "event_type",
        "actor",
        "created_at",
    )

    list_filter = (
        "event_type",
        "created_at",
    )

    search_fields = (
        "school__name",
        "description",
    )

    ordering = ("-created_at",)

    readonly_fields = (
        "id",
        "school",
        "subscription",
        "event_type",
        "description",
        "metadata",
        "actor",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False