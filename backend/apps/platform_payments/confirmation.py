
import calendar

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.subscriptions.models import (
    SchoolSubscription,
    SubscriptionEvent,
)

from .models import (
    BillingInvoice,
    PlatformPayment,
)
from .services import (
    PaystackError,
    verify_paystack_transaction,
)


def _add_one_month(value):
    """Add one calendar month while keeping the date valid."""
    year = value.year
    month = value.month + 1

    if month > 12:
        year += 1
        month = 1

    last_day = calendar.monthrange(year, month)[1]
    day = min(value.day, last_day)

    return value.replace(
        year=year,
        month=month,
        day=day,
    )


def _get_gateway_paid_at(value):
    """Convert Paystack's paid_at value into an aware datetime."""
    if not value:
        return timezone.now()

    if not isinstance(value, str):
        raise PaystackError(
            "Paystack returned an invalid payment date."
        )

    paid_at = parse_datetime(value)

    if paid_at is None:
        raise PaystackError(
            "Paystack returned an invalid payment date."
        )

    if timezone.is_naive(paid_at):
        paid_at = timezone.make_aware(
            paid_at,
            timezone.get_current_timezone(),
        )

    return paid_at


def _get_verified_transaction(reference):
    """Verify a transaction directly with Paystack."""
    verified = verify_paystack_transaction(reference)

    if not isinstance(verified, dict):
        raise PaystackError(
            "Paystack returned an invalid verification response."
        )

    if verified.get("status") != "success":
        raise PaystackError(
            "Paystack has not confirmed a successful payment."
        )

    if verified.get("reference") != reference:
        raise PaystackError(
            "The verified transaction reference does not match."
        )

    amount = verified.get("amount")

    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
    ):
        raise PaystackError(
            "Paystack returned an invalid transaction amount."
        )

    currency = verified.get("currency")

    if not isinstance(currency, str) or len(currency) != 3:
        raise PaystackError(
            "Paystack returned an invalid transaction currency."
        )

    transaction_id = verified.get("transaction_id")

    if transaction_id is None or isinstance(transaction_id, bool):
        raise PaystackError(
            "Paystack did not return a valid transaction ID."
        )

    transaction_id = str(transaction_id).strip()

    if not transaction_id:
        raise PaystackError(
            "Paystack did not return a valid transaction ID."
        )

    channel = verified.get("channel") or ""

    if not isinstance(channel, str):
        raise PaystackError(
            "Paystack returned an invalid payment channel."
        )

    return {
        "reference": reference,
        "amount": amount,
        "currency": currency.upper(),
        "status": "success",
        "transaction_id": transaction_id,
        "paid_at": verified.get("paid_at"),
        "channel": channel,
    }


def _already_processed_result(payment, invoice):
    """Return an idempotent response for an already confirmed payment."""
    return {
        "success": True,
        "already_processed": True,
        "reference": payment.reference,
        "payment_id": str(payment.pk),
        "invoice_id": str(invoice.pk),
        "subscription_id": str(invoice.subscription_id),
    }


def confirm_platform_payment(reference):
    """
    Verify and atomically confirm a Paystack payment.

    Financial records are only updated after direct Paystack verification.
    """
    if not isinstance(reference, str) or not reference.strip():
        raise PaystackError(
            "A valid payment reference is required."
        )

    reference = reference.strip()

    try:
        local_payment = PlatformPayment.objects.get(
            reference=reference
        )
    except PlatformPayment.DoesNotExist as exc:
        raise PaystackError(
            "No payment attempt was found for this reference."
        ) from exc

    if local_payment.provider != PlatformPayment.Provider.PAYSTACK:
        raise PaystackError(
            "Unsupported payment provider."
        )

    # Never hold database locks during the external Paystack request.
    verified = _get_verified_transaction(reference)

    paid_at = _get_gateway_paid_at(verified["paid_at"])
    transaction_id = verified["transaction_id"]

    gateway_response = {
        "reference": verified["reference"],
        "amount": verified["amount"],
        "currency": verified["currency"],
        "status": verified["status"],
        "transaction_id": transaction_id,
        "paid_at": verified["paid_at"],
        "channel": verified["channel"],
    }

    with transaction.atomic():
        try:
            payment = (
                PlatformPayment.objects
                .select_for_update()
                .get(reference=reference)
            )
        except PlatformPayment.DoesNotExist as exc:
            raise PaystackError(
                "No payment attempt was found for this reference."
            ) from exc

        if payment.provider != PlatformPayment.Provider.PAYSTACK:
            raise PaystackError(
                "Unsupported payment provider."
            )

        try:
            invoice = (
                BillingInvoice.objects
                .select_for_update()
                .get(pk=payment.invoice_id)
            )
        except BillingInvoice.DoesNotExist as exc:
            raise PaystackError(
                "The invoice associated with this payment was not found."
            ) from exc

        if payment.status == PlatformPayment.Status.SUCCESS:
            if invoice.status != BillingInvoice.Status.PAID:
                raise PaystackError(
                    "The successful payment has an inconsistent invoice state."
                )

            return _already_processed_result(payment, invoice)

        if payment.status != PlatformPayment.Status.PENDING:
            raise PaystackError(
                "This payment is no longer pending and cannot be confirmed."
            )

        if invoice.status != BillingInvoice.Status.PENDING:
            raise PaystackError(
                "This invoice is no longer awaiting payment."
            )

        if (
            verified["amount"] != payment.amount
            or verified["currency"] != payment.currency.upper()
        ):
            raise PaystackError(
                "The verified transaction does not match this payment."
            )

        if (
            payment.amount != invoice.amount_due
            or payment.currency.upper() != invoice.currency.upper()
        ):
            raise PaystackError(
                "The payment does not match the invoice amount or currency."
            )

        try:
            subscription = (
                SchoolSubscription.objects
                .select_for_update()
                .get(pk=invoice.subscription_id)
            )
        except SchoolSubscription.DoesNotExist as exc:
            raise PaystackError(
                "The subscription associated with this invoice was not found."
            ) from exc

        if subscription.school_id != invoice.school_id:
            raise PaystackError(
                "The invoice and subscription school records do not match."
            )

        if subscription.currency.upper() != invoice.currency.upper():
            raise PaystackError(
                "The invoice currency does not match the subscription."
            )

        allowed_subscription_statuses = {
            SchoolSubscription.Status.PENDING,
            SchoolSubscription.Status.TRIALING,
            SchoolSubscription.Status.ACTIVE,
            SchoolSubscription.Status.PAST_DUE,
        }

        if subscription.status not in allowed_subscription_statuses:
            raise PaystackError(
                "This subscription is not eligible for payment confirmation."
            )

        now = timezone.now()
        is_renewal = subscription.started_at is not None

        if (
            subscription.current_period_end
            and subscription.current_period_end > now
        ):
            period_start = subscription.current_period_end
        else:
            period_start = now

        period_end = _add_one_month(period_start)
        previous_status = subscription.status

        # Confirm the payment and release any checkout initialization claim.
        payment.status = PlatformPayment.Status.SUCCESS
        payment.gateway_transaction_id = transaction_id
        payment.channel = verified["channel"]
        payment.paid_at = paid_at
        payment.gateway_response = gateway_response
        payment.failure_reason = ""

        payment.initialization_token = None
        payment.initialization_started_at = None

        payment.save(
            update_fields=[
                "status",
                "gateway_transaction_id",
                "channel",
                "paid_at",
                "gateway_response",
                "failure_reason",
                "initialization_token",
                "initialization_started_at",
                "updated_at",
            ]
        )

        invoice.status = BillingInvoice.Status.PAID
        invoice.paid_at = paid_at

        invoice.save(
            update_fields=[
                "status",
                "paid_at",
                "updated_at",
            ]
        )

        subscription.status = SchoolSubscription.Status.ACTIVE
        subscription.trial_started_at = None
        subscription.trial_ends_at = None

        if subscription.started_at is None:
            subscription.started_at = paid_at

        subscription.current_period_start = period_start
        subscription.current_period_end = period_end
        subscription.grace_period_ends_at = None
        subscription.cancel_at_period_end = False
        subscription.canceled_at = None
        subscription.suspended_at = None
        subscription.suspension_reason = ""
        subscription.ended_at = None

        subscription.save(
            update_fields=[
                "status",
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
                "updated_at",
            ]
        )

        event_metadata = {
            "payment_id": str(payment.pk),
            "payment_reference": payment.reference,
            "invoice_id": str(invoice.pk),
            "invoice_number": invoice.invoice_number,
            "amount": payment.amount,
            "currency": payment.currency,
            "gateway_transaction_id": transaction_id,
            "previous_subscription_status": previous_status,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
        }

        SubscriptionEvent.objects.create(
            school=subscription.school,
            subscription=subscription,
            event_type=SubscriptionEvent.EventType.PAYMENT_CONFIRMED,
            description=(
                f"Payment confirmed for invoice {invoice.invoice_number}."
            ),
            metadata=event_metadata,
        )

        if is_renewal:
            event_type = SubscriptionEvent.EventType.RENEWED
            description = (
                f"Subscription renewed through "
                f"{period_end.strftime('%d %B %Y')}."
            )
        else:
            event_type = SubscriptionEvent.EventType.ACTIVATED
            description = (
                f"Subscription activated through "
                f"{period_end.strftime('%d %B %Y')}."
            )

        SubscriptionEvent.objects.create(
            school=subscription.school,
            subscription=subscription,
            event_type=event_type,
            description=description,
            metadata=event_metadata,
        )

        return {
            "success": True,
            "already_processed": False,
            "reference": payment.reference,
            "payment_id": str(payment.pk),
            "invoice_id": str(invoice.pk),
            "subscription_id": str(subscription.pk),
            "subscription_status": subscription.status,
            "current_period_start": period_start.isoformat(),
            "current_period_end": period_end.isoformat(),
        }
