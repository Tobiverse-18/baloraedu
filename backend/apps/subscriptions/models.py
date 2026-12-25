import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class SubscriptionPlan(models.Model):
    """
    A subscription plan created and managed by the Balora Edu Super Admin.

    Prices are stored in kobo to avoid floating-point errors.
    """

    class BillingInterval(models.TextChoices):
        MONTHLY = "monthly", "Monthly"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(max_length=100)
    code = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    price_amount = models.PositiveBigIntegerField(
        help_text="Subscription price in the smallest currency unit (kobo for NGN)."
    )
    currency = models.CharField(max_length=3, default="NGN")

    billing_interval = models.CharField(
        max_length=20,
        choices=BillingInterval.choices,
        default=BillingInterval.MONTHLY,
    )

    student_limit = models.PositiveIntegerField()

    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_order", "name"]
        indexes = [
            models.Index(
                fields=["is_active", "display_order"],
                name="sub_plan_active_order_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if self.student_limit < 1:
            raise ValidationError({
                "student_limit": "A subscription plan must allow at least one student."
            })

        if self.currency:
            self.currency = self.currency.upper()

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class SubscriptionSettings(models.Model):
    """
    Global subscription configuration.

    Only one settings record is allowed, identified by primary key 1.
    """

    id = models.PositiveSmallIntegerField(
        primary_key=True,
        default=1,
        editable=False,
    )

    trial_enabled = models.BooleanField(default=False)
    trial_duration_days = models.PositiveSmallIntegerField(default=0)
    automatically_start_trial = models.BooleanField(default=True)

    grace_period_days = models.PositiveSmallIntegerField(default=0)
    allow_access_during_grace_period = models.BooleanField(default=True)

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subscription_settings_updates",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Subscription Settings"
        verbose_name_plural = "Subscription Settings"

    def clean(self):
        super().clean()

        if self.pk != 1:
            raise ValidationError(
                "Only one Subscription Settings record is permitted."
            )

        if self.trial_enabled and self.trial_duration_days < 1:
            raise ValidationError({
                "trial_duration_days": (
                    "Trial duration must be at least one day when trials are enabled."
                )
            })

    def save(self, *args, **kwargs):
        if self.pk is None:
            self.pk = 1
        elif self.pk != 1:
            raise ValidationError(
                "Only one Subscription Settings record is permitted."
            )

        self.full_clean()
        return super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        settings_object, _ = cls.objects.get_or_create(pk=1)
        return settings_object

    def __str__(self):
        return "Balora Edu Subscription Settings"


class SchoolSubscription(models.Model):
    """
    Subscription history and current subscription status for a school.

    Plan details are snapshotted so that editing a plan does not
    silently change the terms of an existing subscription.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending Payment"
        TRIALING = "trialing", "Trialing"
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past Due"
        EXPIRED = "expired", "Expired"
        CANCELED = "canceled", "Canceled"
        SUSPENDED = "suspended", "Suspended"

    class BillingInterval(models.TextChoices):
        MONTHLY = "monthly", "Monthly"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )

    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,
        related_name="school_subscriptions",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    # Historical plan snapshots.
    plan_name_snapshot = models.CharField(max_length=100)
    billing_interval_snapshot = models.CharField(
        max_length=20,
        choices=BillingInterval.choices,
    )
    price_amount = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="NGN")
    student_limit = models.PositiveIntegerField()

    # Trial information.
    trial_started_at = models.DateTimeField(null=True, blank=True)
    trial_ends_at = models.DateTimeField(null=True, blank=True)

    # Subscription billing period.
    started_at = models.DateTimeField(null=True, blank=True)
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)

    # Grace period.
    grace_period_ends_at = models.DateTimeField(null=True, blank=True)

    # Cancellation information.
    cancel_at_period_end = models.BooleanField(default=False)
    canceled_at = models.DateTimeField(null=True, blank=True)

    # Suspension information.
    suspended_at = models.DateTimeField(null=True, blank=True)
    suspension_reason = models.TextField(blank=True)

    ended_at = models.DateTimeField(null=True, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_school_subscriptions",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["school"],
                condition=Q(
                    status__in=[
                        "pending",
                        "trialing",
                        "active",
                        "past_due",
                        "suspended",
                    ]
                ),
                name="uniq_school_current_sub",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status"],
                name="sub_school_status_idx",
            ),
            models.Index(
                fields=["status", "current_period_end"],
                name="sub_status_period_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.student_limit is not None and self.student_limit < 1:
            errors["student_limit"] = (
                "The subscription must allow at least one student."
            )

        if self.currency:
            self.currency = self.currency.upper()

        if (
            self.trial_started_at
            and self.trial_ends_at
            and self.trial_ends_at <= self.trial_started_at
        ):
            errors["trial_ends_at"] = (
                "Trial end time must be later than trial start time."
            )

        if (
            self.current_period_start
            and self.current_period_end
            and self.current_period_end <= self.current_period_start
        ):
            errors["current_period_end"] = (
                "Billing period end must be later than its start."
            )

        if self.ended_at and self.started_at and self.ended_at < self.started_at:
            errors["ended_at"] = (
                "Subscription end time cannot be before its start time."
            )

        if self.status == self.Status.TRIALING:
            if not self.trial_started_at or not self.trial_ends_at:
                errors["trial_ends_at"] = (
                    "A trial subscription must have trial start and end dates."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.school.name} - {self.plan_name_snapshot}"


class SubscriptionEvent(models.Model):
    """
    Audit trail for subscription-related activities.

    Events should be created whenever a significant subscription
    action occurs.
    """

    class EventType(models.TextChoices):
        SUBSCRIPTION_CREATED = "subscription_created", "Subscription Created"
        TRIAL_STARTED = "trial_started", "Trial Started"
        PAYMENT_CONFIRMED = "payment_confirmed", "Payment Confirmed"
        ACTIVATED = "activated", "Subscription Activated"
        RENEWED = "renewed", "Subscription Renewed"
        PLAN_CHANGED = "plan_changed", "Plan Changed"
        PAST_DUE = "past_due", "Payment Past Due"
        GRACE_STARTED = "grace_started", "Grace Period Started"
        EXPIRED = "expired", "Subscription Expired"
        CANCELED = "canceled", "Subscription Canceled"
        SUSPENDED = "suspended", "Subscription Suspended"
        REACTIVATED = "reactivated", "Subscription Reactivated"
        MANUALLY_EXTENDED = "manually_extended", "Manually Extended"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="subscription_events",
    )

    subscription = models.ForeignKey(
        SchoolSubscription,
        on_delete=models.PROTECT,
        related_name="events",
    )

    event_type = models.CharField(
        max_length=40,
        choices=EventType.choices,
    )

    description = models.TextField(blank=True)

    metadata = models.JSONField(default=dict, blank=True)

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subscription_events",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["school", "created_at"],
                name="sub_event_school_date_idx",
            ),
            models.Index(
                fields=["subscription", "created_at"],
                name="sub_event_sub_date_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.school_id
            and self.subscription_id
            and self.subscription.school_id != self.school_id
        ):
            raise ValidationError({
                "school": "The event's school must match the subscription's school."
            })

        if not isinstance(self.metadata, dict):
            raise ValidationError({
                "metadata": "Event metadata must be a JSON object."
            })

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(
                "Subscription events are immutable and cannot be edited."
            )

        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Subscription events are immutable and cannot be deleted."
        )

    def __str__(self):
        return f"{self.school.name} - {self.get_event_type_display()}"