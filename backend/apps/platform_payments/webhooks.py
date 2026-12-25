
import hashlib
import hmac
import json

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .confirmation import confirm_platform_payment
from .models import PaymentWebhookEvent
from .services import PaystackError


class InvalidWebhookRequest(PaystackError):
    """Raised when a webhook request fails signature or payload validation."""


def verify_paystack_webhook_signature(raw_body, signature):
    secret_key = getattr(
        settings,
        "PAYSTACK_SECRET_KEY",
        "",
    ).strip()

    if not secret_key:
        raise PaystackError(
            "Paystack secret key is not configured."
        )

    if not isinstance(raw_body, bytes) or not raw_body:
        raise InvalidWebhookRequest(
            "Webhook request body is empty or invalid."
        )

    if not isinstance(signature, str) or not signature.strip():
        raise InvalidWebhookRequest(
            "Paystack webhook signature is missing."
        )

    expected_signature = hmac.new(
        secret_key.encode("utf-8"),
        raw_body,
        hashlib.sha512,
    ).hexdigest()

    if not hmac.compare_digest(
        expected_signature,
        signature.strip(),
    ):
        raise InvalidWebhookRequest(
            "Invalid Paystack webhook signature."
        )

    return True


def _get_webhook_event_payload(raw_body):
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidWebhookRequest(
            "Webhook payload is not valid JSON."
        ) from exc

    if not isinstance(payload, dict):
        raise InvalidWebhookRequest(
            "Webhook payload must be a JSON object."
        )

    event_type = payload.get("event")

    if not isinstance(event_type, str) or not event_type.strip():
        raise InvalidWebhookRequest(
            "Webhook event type is missing."
        )

    data = payload.get("data")

    if not isinstance(data, dict):
        raise InvalidWebhookRequest(
            "Webhook event data is missing or invalid."
        )

    reference = data.get("reference", "")

    if reference is not None and not isinstance(reference, str):
        raise InvalidWebhookRequest(
            "Webhook payment reference is invalid."
        )

    reference = reference or ""

    if len(reference) > 100:
        raise InvalidWebhookRequest(
            "Webhook payment reference is too long."
        )

    return payload, event_type.strip(), reference


def _get_or_create_webhook_event(
    event_hash,
    event_type,
    reference,
    payload,
):
    try:
        with transaction.atomic():
            event, created = PaymentWebhookEvent.objects.get_or_create(
                event_hash=event_hash,
                defaults={
                    "provider": PaymentWebhookEvent.Provider.PAYSTACK,
                    "event_type": event_type,
                    "reference": reference,
                    "signature_valid": True,
                    "payload": payload,
                    "processing_status": (
                        PaymentWebhookEvent.ProcessingStatus.RECEIVED
                    ),
                },
            )

            return event, created

    except IntegrityError:
        # Another request may have inserted the same event between
        # our initial lookup and insert.
        event = PaymentWebhookEvent.objects.get(
            event_hash=event_hash,
        )

        return event, False


def _claim_webhook_event(event_id):
    """
    Claim an event for processing.

    This transaction is deliberately short. It commits the PROCESSING
    status before any external Paystack network request is made.

    Concurrent deliveries may both reach payment verification.
    Payment confirmation itself provides the financial idempotency
    protection.
    """
    with transaction.atomic():
        event = (
            PaymentWebhookEvent.objects
            .select_for_update()
            .get(pk=event_id)
        )

        if event.processing_status in (
            PaymentWebhookEvent.ProcessingStatus.PROCESSED,
            PaymentWebhookEvent.ProcessingStatus.IGNORED,
        ):
            return event, False

        event.processing_status = (
            PaymentWebhookEvent.ProcessingStatus.PROCESSING
        )
        event.processing_error = ""
        event.processed_at = None

        event.save(
            update_fields=[
                "processing_status",
                "processing_error",
                "processed_at",
            ]
        )

        return event, True


def _mark_webhook_ignored(event_id):
    """Mark an unsupported event as ignored."""
    with transaction.atomic():
        event = (
            PaymentWebhookEvent.objects
            .select_for_update()
            .get(pk=event_id)
        )

        if event.processing_status in (
            PaymentWebhookEvent.ProcessingStatus.PROCESSED,
            PaymentWebhookEvent.ProcessingStatus.IGNORED,
        ):
            return event

        event.processing_status = (
            PaymentWebhookEvent.ProcessingStatus.IGNORED
        )
        event.processing_error = ""
        event.processed_at = timezone.now()

        event.save(
            update_fields=[
                "processing_status",
                "processing_error",
                "processed_at",
            ]
        )

        return event


def _mark_webhook_processed(event_id):
    """Commit successful processing without holding a network request."""
    with transaction.atomic():
        event = (
            PaymentWebhookEvent.objects
            .select_for_update()
            .get(pk=event_id)
        )

        if event.processing_status in (
            PaymentWebhookEvent.ProcessingStatus.PROCESSED,
            PaymentWebhookEvent.ProcessingStatus.IGNORED,
        ):
            return event

        # Another concurrent delivery may have marked the event
        # FAILED while this delivery successfully confirmed payment.
        # FAILED -> PROCESSING -> PROCESSED is a valid lifecycle.
        if (
            event.processing_status
            == PaymentWebhookEvent.ProcessingStatus.FAILED
        ):
            event.processing_status = (
                PaymentWebhookEvent.ProcessingStatus.PROCESSING
            )
            event.processing_error = ""
            event.processed_at = None
            event.save(
                update_fields=[
                    "processing_status",
                    "processing_error",
                    "processed_at",
                ]
            )

        event.processing_status = (
            PaymentWebhookEvent.ProcessingStatus.PROCESSED
        )
        event.processing_error = ""
        event.processed_at = timezone.now()

        event.save(
            update_fields=[
                "processing_status",
                "processing_error",
                "processed_at",
            ]
        )

        return event


def _mark_webhook_failed(event_id, exc):
    """
    Record a failed processing attempt without storing arbitrary
    gateway responses or unexpected exception details.
    """
    if isinstance(exc, InvalidWebhookRequest):
        safe_error = "Invalid webhook request."
    elif isinstance(exc, PaystackError):
        safe_error = "Paystack verification failed."
    else:
        safe_error = (
            f"{type(exc).__name__}: Webhook processing failed."
        )

    PaymentWebhookEvent.objects.filter(
        pk=event_id,
    ).exclude(
        processing_status__in=[
            PaymentWebhookEvent.ProcessingStatus.PROCESSED,
            PaymentWebhookEvent.ProcessingStatus.IGNORED,
        ],
    ).update(
        processing_status=(
            PaymentWebhookEvent.ProcessingStatus.FAILED
        ),
        processing_error=safe_error[:5000],
        processed_at=timezone.now(),
    )


def process_paystack_webhook(raw_body, signature):
    """
    Process an authenticated Paystack webhook.

    Processing stages:

    1. Verify the HMAC signature.
    2. Validate the JSON payload.
    3. Create or retrieve the webhook event.
    4. Commit the PROCESSING state.
    5. Verify successful payments directly with Paystack.
    6. Confirm the payment using the atomic confirmation service.
    7. Commit the final webhook processing status.

    No database transaction is held open during Paystack network calls.
    """

    # ---------------------------------------------------------
    # 1. Authenticate the webhook.
    # ---------------------------------------------------------
    verify_paystack_webhook_signature(
        raw_body,
        signature,
    )

    # ---------------------------------------------------------
    # 2. Parse and validate the webhook payload.
    # ---------------------------------------------------------
    event_hash = hashlib.sha256(raw_body).hexdigest()

    payload, event_type, reference = _get_webhook_event_payload(
        raw_body,
    )

    # ---------------------------------------------------------
    # 3. Persist or retrieve the webhook event.
    # ---------------------------------------------------------
    event, created = _get_or_create_webhook_event(
        event_hash=event_hash,
        event_type=event_type,
        reference=reference,
        payload=payload,
    )

    # ---------------------------------------------------------
    # 4. Claim the event in a short database transaction.
    # ---------------------------------------------------------
    event, should_process = _claim_webhook_event(event.pk)

    if not should_process:
        return {
            "success": True,
            "duplicate": True,
            "event_id": str(event.pk),
            "processing_status": event.processing_status,
        }

    # ---------------------------------------------------------
    # 5. Ignore event types we do not handle.
    # ---------------------------------------------------------
    if event_type != "charge.success":
        event = _mark_webhook_ignored(event.pk)

        return {
            "success": True,
            "duplicate": not created,
            "event_id": str(event.pk),
            "processing_status": event.processing_status,
        }

    # ---------------------------------------------------------
    # 6. A successful charge must contain a reference.
    # ---------------------------------------------------------
    if not reference:
        error = InvalidWebhookRequest(
            "Successful charge webhook has no payment reference."
        )

        _mark_webhook_failed(event.pk, error)

        raise error

    try:
        # IMPORTANT:
        # This call happens OUTSIDE any webhook database transaction.
        #
        # The confirmation service independently verifies the
        # transaction with Paystack and atomically updates the
        # payment, invoice, subscription and audit events.
        confirmation = confirm_platform_payment(reference)

        # -----------------------------------------------------
        # 7. Mark the webhook as successfully processed.
        # -----------------------------------------------------
        event = _mark_webhook_processed(event.pk)

        return {
            "success": True,
            "duplicate": not created,
            "event_id": str(event.pk),
            "processing_status": event.processing_status,
            "confirmation": confirmation,
        }

    except Exception as exc:
        # The confirmation service rolls back its own transaction
        # if payment, invoice, subscription or audit updates fail.
        #
        # Save the webhook failure separately so Paystack can retry.
        _mark_webhook_failed(event.pk, exc)

        raise
