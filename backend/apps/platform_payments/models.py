
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.schools.models import School
from apps.subscriptions.models import SchoolSubscription


def generate_invoice_number():
    return f"BAL-{uuid.uuid4().hex[:16].upper()}"


def validate_status_transition(original_status, new_status, allowed):
    """Reject status changes that violate the financial lifecycle."""
    if original_status == new_status:
        return

    if new_status not in allowed.get(original_status, set()):
        raise ValidationError(
            f"Invalid status transition: {original_status} -> {new_status}."
        )


class BillingInvoice(models.Model):
    """
    Invoice issued to a school for a BaloraEdu subscription.

    Financial amounts are stored in the smallest currency unit (kobo).
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        VOID = "void", "Void"
        EXPIRED = "expired", "Expired"

    STATUS_TRANSITIONS = {
        Status.PENDING: {
            Status.PAID,
            Status.VOID,
            Status.EXPIRED,
        },
        Status.PAID: set(),
        Status.VOID: set(),
        Status.EXPIRED: set(),
    }

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    invoice_number = models.CharField(
        max_length=40,
        unique=True,
        default=generate_invoice_number,
        editable=False,
    )

    school = models.ForeignKey(
        School,
        on_delete=models.PROTECT,
        related_name="platform_billing_invoices",
    )

    subscription = models.ForeignKey(
        SchoolSubscription,
        on_delete=models.PROTECT,
        related_name="billing_invoices",
    )

    description = models.CharField(max_length=255)

    amount_due = models.PositiveBigIntegerField(
        help_text="Invoice amount in the smallest currency unit (kobo)."
    )

    currency = models.CharField(
        max_length=3,
        default="NGN",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    issued_at = models.DateTimeField(default=timezone.now)

    due_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    paid_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    metadata = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["school", "status"],
                name="platform_inv_school_status_idx",
            ),
            models.Index(
                fields=["status", "due_at"],
                name="platform_inv_status_due_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_due__gt=0),
                name="plat_inv_amount_positive",
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.school_id
            and self.subscription_id
            and self.school_id != self.subscription.school_id
        ):
            raise ValidationError({
                "subscription": (
                    "The subscription must belong to the invoice school."
                )
            })

        if self.amount_due is not None and self.amount_due <= 0:
            raise ValidationError({
                "amount_due": "Invoice amount must be greater than zero."
            })

        if self.currency:
            self.currency = self.currency.upper()

            if len(self.currency) != 3:
                raise ValidationError({
                    "currency": "Currency must be a three-letter code."
                })

        if not isinstance(self.metadata, dict):
            raise ValidationError({
                "metadata": "Invoice metadata must be a dictionary."
            })

        if self.status == self.Status.PAID and not self.paid_at:
            raise ValidationError({
                "paid_at": "A paid invoice must have a payment date."
            })

        if self.status != self.Status.PAID and self.paid_at:
            raise ValidationError({
                "paid_at": "Only a paid invoice can have a payment date."
            })

    def save(self, *args, **kwargs):
        self.full_clean()

        if not self._state.adding:
            try:
                original = BillingInvoice.objects.get(pk=self.pk)
            except BillingInvoice.DoesNotExist:
                raise ValidationError(
                    "The original invoice no longer exists."
                )

            identity_fields = (
                "invoice_number",
                "school_id",
                "subscription_id",
            )

            for field in identity_fields:
                if getattr(self, field) != getattr(original, field):
                    raise ValidationError(
                        f"Invoice field '{field}' cannot be changed."
                    )

            validate_status_transition(
                original.status,
                self.status,
                self.STATUS_TRANSITIONS,
            )

            if self.status == self.Status.PAID and (
                original.status != self.Status.PAID
            ):
                if not self.paid_at:
                    raise ValidationError(
                        "A paid invoice must have a payment date."
                    )

            if original.status == self.Status.PAID:
                protected_fields = (
                    field.name
                    for field in self._meta.concrete_fields
                    if field.name not in {
                        "id",
                        "updated_at",
                    }
                )

                for field in protected_fields:
                    if getattr(self, field) != getattr(original, field):
                        raise ValidationError(
                            "A paid invoice cannot be modified."
                        )

            if self.payments.exists():
                financial_fields = (
                    "description",
                    "amount_due",
                    "currency",
                    "issued_at",
                    "due_at",
                )

                for field in financial_fields:
                    if getattr(self, field) != getattr(original, field):
                        raise ValidationError(
                            f"Invoice field '{field}' cannot be changed "
                            "after a payment attempt has been created."
                        )

        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.invoice_number} - {self.school}"


class PlatformPayment(models.Model):
    """
    A payment attempt against a BaloraEdu billing invoice.

    This model is exclusively for payments made to BaloraEdu.
    It is not used for school fee collections.
    """

    class Provider(models.TextChoices):
        PAYSTACK = "paystack", "Paystack"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Successful"
        FAILED = "failed", "Failed"
        ABANDONED = "abandoned", "Abandoned"

    STATUS_TRANSITIONS = {
        Status.PENDING: {
            Status.SUCCESS,
            Status.FAILED,
            Status.ABANDONED,
        },
        Status.SUCCESS: set(),
        Status.FAILED: set(),
        Status.ABANDONED: set(),
    }

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    invoice = models.ForeignKey(
        BillingInvoice,
        on_delete=models.PROTECT,
        related_name="payments",
    )

    provider = models.CharField(
        max_length=20,
        choices=Provider.choices,
        default=Provider.PAYSTACK,
    )

    reference = models.CharField(
        max_length=100,
        unique=True,
    )

    gateway_transaction_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        unique=True,
    )

    amount = models.PositiveBigIntegerField(
        help_text="Payment amount in kobo."
    )

    currency = models.CharField(
        max_length=3,
        default="NGN",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    authorization_url = models.URLField(
        max_length=1000,
        blank=True,
    )

    access_code = models.CharField(
        max_length=255,
        blank=True,
    )

    # Checkout initialization concurrency protection.
    initialization_token = models.UUIDField(
        null=True,
        blank=True,
        editable=False,
    )

    initialization_started_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    channel = models.CharField(
        max_length=50,
        blank=True,
    )

    paid_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    gateway_response = models.JSONField(
        default=dict,
        blank=True,
    )

    failure_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["status", "created_at"],
                name="platform_pay_status_date_idx",
            ),
            models.Index(
                fields=["invoice", "status"],
                name="plat_pay_inv_status_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="plat_pay_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        initialization_token__isnull=True,
                        initialization_started_at__isnull=True,
                    )
                    | models.Q(
                        initialization_token__isnull=False,
                        initialization_started_at__isnull=False,
                    )
                ),
                name="plat_pay_init_claim_pair",
            ),
        ]

    def clean(self):
        super().clean()

        if self.currency:
            self.currency = self.currency.upper()

            if len(self.currency) != 3:
                raise ValidationError({
                    "currency": "Currency must be a three-letter code."
                })

        if self.invoice_id:
            if self.amount != self.invoice.amount_due:
                raise ValidationError({
                    "amount": "Payment amount must match the invoice amount."
                })

            if self.currency != self.invoice.currency.upper():
                raise ValidationError({
                    "currency": (
                        "Payment currency must match the invoice currency."
                    )
                })

        if not isinstance(self.gateway_response, dict):
            raise ValidationError({
                "gateway_response": (
                    "Gateway response must be a dictionary."
                )
            })

        if (
            (self.initialization_token is None)
            != (self.initialization_started_at is None)
        ):
            raise ValidationError({
                "initialization_token": (
                    "The initialization token and timestamp "
                    "must either both be set or both be empty."
                )
            })

        if (
            self.initialization_started_at
            and self.initialization_started_at > timezone.now()
        ):
            raise ValidationError({
                "initialization_started_at": (
                    "The initialization timestamp cannot be in the future."
                )
            })

        if self.status == self.Status.SUCCESS and not self.paid_at:
            raise ValidationError({
                "paid_at": (
                    "A successful payment must have a payment date."
                )
            })

        if self.status != self.Status.SUCCESS and self.paid_at:
            raise ValidationError({
                "paid_at": (
                    "Only a successful payment can have a payment date."
                )
            })

        if self.status != self.Status.PENDING and (
            self.initialization_token is not None
            or self.initialization_started_at is not None
        ):
            raise ValidationError({
                "initialization_token": (
                    "Only a pending payment can have an active "
                    "initialization claim."
                )
            })

    def save(self, *args, **kwargs):
        self.full_clean()

        if not self._state.adding:
            try:
                original = PlatformPayment.objects.get(pk=self.pk)
            except PlatformPayment.DoesNotExist:
                raise ValidationError(
                    "The original payment no longer exists."
                )

            immutable_fields = (
                "invoice_id",
                "provider",
                "reference",
                "amount",
                "currency",
            )

            for field in immutable_fields:
                if getattr(self, field) != getattr(original, field):
                    raise ValidationError(
                        f"Payment field '{field}' cannot be changed."
                    )

            validate_status_transition(
                original.status,
                self.status,
                self.STATUS_TRANSITIONS,
            )

            if self.status == self.Status.SUCCESS:
                if not self.paid_at:
                    raise ValidationError(
                        "A successful payment must have a payment date."
                    )

            if original.status == self.Status.SUCCESS:
                protected_fields = (
                    field.name
                    for field in self._meta.concrete_fields
                    if field.name not in {
                        "id",
                        "updated_at",
                    }
                )

                for field in protected_fields:
                    if getattr(self, field) != getattr(original, field):
                        raise ValidationError(
                            "A successful payment cannot be modified."
                        )

        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference} - {self.status}"


class PaymentWebhookEvent(models.Model):
    """
    Stores incoming Paystack webhook events.

    event_hash identifies duplicate deliveries of the same raw payload.
    """

    class Provider(models.TextChoices):
        PAYSTACK = "paystack", "Paystack"

    class ProcessingStatus(models.TextChoices):
        RECEIVED = "received", "Received"
        PROCESSING = "processing", "Processing"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"
        IGNORED = "ignored", "Ignored"

    PROCESSING_TRANSITIONS = {
        ProcessingStatus.RECEIVED: {
            ProcessingStatus.PROCESSING,
            ProcessingStatus.FAILED,
            ProcessingStatus.IGNORED,
        },
        ProcessingStatus.PROCESSING: {
            ProcessingStatus.PROCESSED,
            ProcessingStatus.FAILED,
            ProcessingStatus.IGNORED,
        },
        ProcessingStatus.FAILED: {
            ProcessingStatus.PROCESSING,
            ProcessingStatus.IGNORED,
        },
        ProcessingStatus.PROCESSED: set(),
        ProcessingStatus.IGNORED: set(),
    }

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.CharField(
        max_length=20,
        choices=Provider.choices,
        default=Provider.PAYSTACK,
    )

    event_type = models.CharField(max_length=100)

    event_hash = models.CharField(
        max_length=64,
        unique=True,
        help_text="SHA-256 hash of the raw webhook request body.",
    )

    reference = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
    )

    signature_valid = models.BooleanField(default=False)

    payload = models.JSONField(default=dict)

    processing_status = models.CharField(
        max_length=20,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.RECEIVED,
    )

    processing_error = models.TextField(blank=True)

    received_at = models.DateTimeField(auto_now_add=True)

    processed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-received_at"]

        indexes = [
            models.Index(
                fields=["processing_status", "received_at"],
                name="platform_webhook_status_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if not isinstance(self.payload, dict):
            raise ValidationError({
                "payload": "Webhook payload must be a dictionary."
            })

        if (
            self.processing_status
            in {
                self.ProcessingStatus.PROCESSED,
                self.ProcessingStatus.FAILED,
                self.ProcessingStatus.IGNORED,
            }
            and not self.processed_at
        ):
            raise ValidationError({
                "processed_at": (
                    "A completed webhook processing attempt "
                    "must have a processing timestamp."
                )
            })

        if (
            self.processing_status
            in {
                self.ProcessingStatus.RECEIVED,
                self.ProcessingStatus.PROCESSING,
            }
            and self.processed_at
        ):
            raise ValidationError({
                "processed_at": (
                    "An unfinished webhook event cannot have "
                    "a processing completion timestamp."
                )
            })

    def save(self, *args, **kwargs):
        self.full_clean()

        if not self._state.adding:
            try:
                original = PaymentWebhookEvent.objects.get(pk=self.pk)
            except PaymentWebhookEvent.DoesNotExist:
                raise ValidationError(
                    "The original webhook event no longer exists."
                )

            immutable_fields = (
                "provider",
                "event_type",
                "event_hash",
                "reference",
                "signature_valid",
                "payload",
                "received_at",
            )

            for field in immutable_fields:
                if getattr(self, field) != getattr(original, field):
                    raise ValidationError(
                        f"Webhook field '{field}' cannot be changed."
                    )

            validate_status_transition(
                original.processing_status,
                self.processing_status,
                self.PROCESSING_TRANSITIONS,
            )

        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.provider}: {self.event_type}"
