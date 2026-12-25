
import math
import uuid
from datetime import timedelta
from urllib.parse import quote, urlparse

import requests

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import PlatformPayment


class PaystackError(Exception):
    """Raised when a Paystack operation fails or returns invalid data."""


PAYMENT_INITIALIZATION_CLAIM_TIMEOUT = timedelta(minutes=5)

# The secret key must only ever be sent to this API host.
PAYSTACK_API_HOST = "api.paystack.co"

# These are the only hosts accepted for Paystack checkout.
PAYSTACK_CHECKOUT_HOSTS = {
    "checkout.paystack.com",
    "standard.paystack.co",
}

MIN_PAYSTACK_TIMEOUT = 1
MAX_PAYSTACK_TIMEOUT = 120


def _get_paystack_headers():
    """
    Build authenticated Paystack request headers.

    The secret key is never returned to the frontend or included
    in error messages.
    """
    secret_key = getattr(
        settings,
        "PAYSTACK_SECRET_KEY",
        "",
    )

    if not isinstance(secret_key, str):
        raise PaystackError(
            "Paystack is not configured. Contact the platform administrator."
        )

    secret_key = secret_key.strip()

    if not secret_key:
        raise PaystackError(
            "Paystack is not configured. Contact the platform administrator."
        )

    return {
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _get_paystack_base_url():
    """
    Return and validate the configured Paystack API URL.

    Restricting the hostname prevents the secret key from being
    sent to an unintended server through configuration mistakes.
    """
    base_url = getattr(
        settings,
        "PAYSTACK_BASE_URL",
        "https://api.paystack.co",
    )

    if not isinstance(base_url, str) or not base_url.strip():
        raise PaystackError(
            "The configured Paystack API URL is invalid."
        )

    base_url = base_url.strip().rstrip("/")

    try:
        parsed_url = urlparse(base_url)
        port = parsed_url.port
    except ValueError as exc:
        raise PaystackError(
            "The configured Paystack API URL is invalid."
        ) from exc

    if (
        parsed_url.scheme.lower() != "https"
        or parsed_url.hostname != PAYSTACK_API_HOST
        or parsed_url.username is not None
        or parsed_url.password is not None
        or port is not None
        or parsed_url.path not in ("", "/")
        or parsed_url.query
        or parsed_url.fragment
    ):
        raise PaystackError(
            "The configured Paystack API URL is not trusted."
        )

    return f"https://{PAYSTACK_API_HOST}"


def _get_paystack_timeout():
    """
    Return a bounded HTTP timeout.

    A timeout that is too large can tie up application workers.
    """
    timeout = getattr(
        settings,
        "PAYSTACK_TIMEOUT",
        30,
    )

    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout < MIN_PAYSTACK_TIMEOUT
        or timeout > MAX_PAYSTACK_TIMEOUT
    ):
        raise PaystackError(
            "The configured Paystack timeout is invalid."
        )

    return timeout


def _make_paystack_request(method, endpoint, payload=None):
    """
    Send an authenticated request to Paystack.

    Redirects are disabled to prevent authenticated requests from
    being redirected to an unexpected destination.

    Only validated JSON responses are returned.
    """
    method = method.upper() if isinstance(method, str) else ""

    if method not in {"GET", "POST"}:
        raise PaystackError(
            "Unsupported Paystack request method."
        )

    if (
        not isinstance(endpoint, str)
        or not endpoint.strip()
        or "://" in endpoint
        or "?" in endpoint
        or "#" in endpoint
        or "\\" in endpoint
    ):
        raise PaystackError(
            "Invalid Paystack API endpoint."
        )

    endpoint = endpoint.strip().lstrip("/")

    if not endpoint or any(
        segment in {".", ".."}
        for segment in endpoint.split("/")
    ):
        raise PaystackError(
            "Invalid Paystack API endpoint."
        )

    url = f"{_get_paystack_base_url()}/{endpoint}"

    try:
        response = requests.request(
            method=method,
            url=url,
            headers=_get_paystack_headers(),
            json=payload,
            timeout=_get_paystack_timeout(),
            allow_redirects=False,
        )

    except requests.Timeout as exc:
        raise PaystackError(
            "Paystack did not respond in time. Please try again."
        ) from exc

    except requests.ConnectionError as exc:
        raise PaystackError(
            "Unable to connect to Paystack. Please try again."
        ) from exc

    except requests.RequestException as exc:
        raise PaystackError(
            "A communication error occurred while contacting Paystack."
        ) from exc

    if not response.ok:
        raise PaystackError(
            "Paystack could not complete the request. Please try again."
        )

    try:
        result = response.json()
    except ValueError as exc:
        raise PaystackError(
            "Paystack returned an invalid response."
        ) from exc

    if not isinstance(result, dict):
        raise PaystackError(
            "Paystack returned an unexpected response format."
        )

    if result.get("status") is not True:
        raise PaystackError(
            "Paystack rejected the request."
        )

    data = result.get("data")

    if not isinstance(data, dict):
        raise PaystackError(
            "Paystack returned an invalid transaction response."
        )

    return data


def _validate_callback_url(callback_url):
    """
    Validate a callback URL supplied by trusted server-side code.

    Local HTTP callbacks remain supported for development.
    Production callback configuration should use HTTPS.
    """
    if not isinstance(callback_url, str) or not callback_url.strip():
        raise PaystackError(
            "A payment callback URL is required."
        )

    callback_url = callback_url.strip()

    try:
        parsed = urlparse(callback_url)
        port = parsed.port
    except ValueError as exc:
        raise PaystackError(
            "The callback URL is invalid."
        ) from exc

    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
        or port == 0
    ):
        raise PaystackError(
            "The callback URL is invalid."
        )

    if not settings.DEBUG and parsed.scheme != "https":
        raise PaystackError(
            "Payment callback URLs must use HTTPS."
        )

    return callback_url


def _validate_authorization_url(authorization_url):
    """Only accept genuine Paystack checkout destinations."""
    if not isinstance(authorization_url, str) or not authorization_url:
        raise PaystackError(
            "Paystack did not return a valid authorization URL."
        )

    try:
        parsed = urlparse(authorization_url)
        port = parsed.port
    except ValueError as exc:
        raise PaystackError(
            "Paystack returned an untrusted authorization URL."
        ) from exc

    if (
        parsed.scheme != "https"
        or parsed.hostname not in PAYSTACK_CHECKOUT_HOSTS
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or parsed.fragment
    ):
        raise PaystackError(
            "Paystack returned an untrusted authorization URL."
        )

    return authorization_url


def _get_owned_initialization_payment(
    payment_id,
    initialization_token,
):
    """
    Lock and validate the payment's initialization claim.

    The transaction ends before the network request begins.
    """
    now = timezone.now()

    try:
        with transaction.atomic():
            payment = (
                PlatformPayment.objects
                .select_for_update()
                .select_related("invoice")
                .get(pk=payment_id)
            )

            if payment.status != PlatformPayment.Status.PENDING:
                raise PaystackError(
                    "Only pending payments can be initialized."
                )

            if payment.provider != PlatformPayment.Provider.PAYSTACK:
                raise PaystackError(
                    "Unsupported payment provider."
                )

            if payment.initialization_token != initialization_token:
                raise PaystackError(
                    "This checkout initialization claim is no longer valid."
                )

            if not payment.initialization_started_at:
                raise PaystackError(
                    "This checkout initialization claim has expired."
                )

            if (
                payment.initialization_started_at
                <= now - PAYMENT_INITIALIZATION_CLAIM_TIMEOUT
            ):
                raise PaystackError(
                    "This checkout initialization claim has expired."
                )

            if payment.authorization_url:
                raise PaystackError(
                    "This payment already has an authorization URL."
                )

            return payment

    except PlatformPayment.DoesNotExist as exc:
        raise PaystackError(
            "The payment record could not be found."
        ) from exc


def _save_initialized_checkout(
    *,
    payment_id,
    initialization_token,
    authorization_url,
    access_code,
):
    """
    Save Paystack checkout details only if this request still owns
    the initialization claim.
    """
    now = timezone.now()

    with transaction.atomic():
        try:
            payment = (
                PlatformPayment.objects
                .select_for_update()
                .get(pk=payment_id)
            )
        except PlatformPayment.DoesNotExist as exc:
            raise PaystackError(
                "The payment record could not be found."
            ) from exc

        if payment.status != PlatformPayment.Status.PENDING:
            raise PaystackError(
                "The payment is no longer pending."
            )

        if payment.initialization_token != initialization_token:
            raise PaystackError(
                "Checkout initialization ownership has changed. "
                "Please retry checkout."
            )

        if not payment.initialization_started_at:
            raise PaystackError(
                "The checkout initialization claim has expired."
            )

        if (
            payment.initialization_started_at
            <= now - PAYMENT_INITIALIZATION_CLAIM_TIMEOUT
        ):
            raise PaystackError(
                "The checkout initialization claim has expired."
            )

        if payment.authorization_url:
            raise PaystackError(
                "This payment already has an authorization URL."
            )

        payment.authorization_url = authorization_url
        payment.access_code = access_code
        payment.initialization_token = None
        payment.initialization_started_at = None

        payment.save(
            update_fields=[
                "authorization_url",
                "access_code",
                "initialization_token",
                "initialization_started_at",
                "updated_at",
            ]
        )

        return payment


def initialize_paystack_transaction(
    payment,
    email,
    callback_url,
    initialization_token,
):
    """
    Initialize Paystack checkout for a claimed pending payment.

    The payment must already have an active initialization claim.
    This function verifies ownership both before and after the
    external Paystack request.

    It never activates subscriptions or marks invoices as paid.
    """
    if not isinstance(payment, PlatformPayment):
        raise PaystackError("Invalid payment record.")

    if payment.pk is None:
        raise PaystackError(
            "The payment must be saved before initialization."
        )

    if not isinstance(initialization_token, uuid.UUID):
        try:
            initialization_token = uuid.UUID(
                str(initialization_token)
            )
        except (TypeError, ValueError, AttributeError) as exc:
            raise PaystackError(
                "Invalid checkout initialization token."
            ) from exc

    if not isinstance(email, str) or not email.strip():
        raise PaystackError(
            "A valid customer email is required."
        )

    email = email.strip()
    callback_url = _validate_callback_url(callback_url)

    # Confirm ownership in a short transaction before making the
    # external request. No database lock is held during the request.
    claimed_payment = _get_owned_initialization_payment(
        payment_id=payment.pk,
        initialization_token=initialization_token,
    )

    invoice = claimed_payment.invoice

    if claimed_payment.amount != invoice.amount_due:
        raise PaystackError(
            "The payment amount does not match its invoice."
        )

    if claimed_payment.currency.upper() != invoice.currency.upper():
        raise PaystackError(
            "The payment currency does not match its invoice."
        )

    payload = {
        "email": email,
        "amount": claimed_payment.amount,
        "reference": claimed_payment.reference,
        "currency": claimed_payment.currency.upper(),
        "callback_url": callback_url,
        "metadata": {
            "payment_id": str(claimed_payment.pk),
            "invoice_id": str(invoice.pk),
            "invoice_number": invoice.invoice_number,
            "school_id": str(invoice.school_id),
        },
    }

    # The database transaction has ended before this network call.
    data = _make_paystack_request(
        method="POST",
        endpoint="transaction/initialize",
        payload=payload,
    )

    returned_reference = data.get("reference")
    authorization_url = data.get("authorization_url")
    access_code = data.get("access_code")

    if returned_reference != claimed_payment.reference:
        raise PaystackError(
            "Paystack returned a mismatched payment reference."
        )

    authorization_url = _validate_authorization_url(
        authorization_url,
    )

    if (
        not isinstance(access_code, str)
        or not access_code.strip()
        or len(access_code) > 255
    ):
        raise PaystackError(
            "Paystack did not return a valid access code."
        )

    saved_payment = _save_initialized_checkout(
        payment_id=claimed_payment.pk,
        initialization_token=initialization_token,
        authorization_url=authorization_url,
        access_code=access_code.strip(),
    )

    return {
        "reference": saved_payment.reference,
        "authorization_url": saved_payment.authorization_url,
        "access_code": saved_payment.access_code,
    }


def verify_paystack_transaction(reference):
    """
    Verify a transaction directly with Paystack.

    This function checks the reference, amount and currency against
    the locally stored payment.

    It returns verified gateway data but does not change payment status.
    """
    if not isinstance(reference, str) or not reference.strip():
        raise PaystackError(
            "A payment reference is required."
        )

    reference = reference.strip()

    if len(reference) > 100:
        raise PaystackError(
            "The payment reference is invalid."
        )

    try:
        payment = PlatformPayment.objects.select_related(
            "invoice"
        ).get(reference=reference)

    except PlatformPayment.DoesNotExist as exc:
        raise PaystackError(
            "No payment attempt was found for this reference."
        ) from exc

    if payment.provider != PlatformPayment.Provider.PAYSTACK:
        raise PaystackError("Unsupported payment provider.")

    endpoint_reference = quote(
        reference,
        safe="",
    )

    data = _make_paystack_request(
        method="GET",
        endpoint=f"transaction/verify/{endpoint_reference}",
    )

    returned_reference = data.get("reference")

    if returned_reference != payment.reference:
        raise PaystackError(
            "The verified transaction reference does not match."
        )

    returned_amount = data.get("amount")

    if (
        isinstance(returned_amount, bool)
        or not isinstance(returned_amount, int)
        or returned_amount != payment.amount
    ):
        raise PaystackError(
            "The verified transaction amount does not match."
        )

    returned_currency = data.get("currency")

    if (
        not isinstance(returned_currency, str)
        or len(returned_currency) != 3
        or returned_currency.upper() != payment.currency.upper()
    ):
        raise PaystackError(
            "The verified transaction currency does not match."
        )

    gateway_status = data.get("status")

    if (
        not isinstance(gateway_status, str)
        or not gateway_status.strip()
    ):
        raise PaystackError(
            "Paystack returned an invalid transaction status."
        )

    transaction_id = data.get("id")

    if (
        isinstance(transaction_id, bool)
        or not isinstance(transaction_id, (int, str))
        or (
            isinstance(transaction_id, int)
            and transaction_id <= 0
        )
        or (
            isinstance(transaction_id, str)
            and not transaction_id.strip()
        )
    ):
        raise PaystackError(
            "Paystack returned an invalid transaction ID."
        )

    paid_at = data.get("paid_at")

    if paid_at is not None and (
        not isinstance(paid_at, str)
        or not paid_at.strip()
    ):
        raise PaystackError(
            "Paystack returned an invalid payment date."
        )

    channel = data.get("channel", "")

    if channel is None:
        channel = ""

    if not isinstance(channel, str):
        raise PaystackError(
            "Paystack returned an invalid payment channel."
        )

    return {
        "reference": returned_reference,
        "amount": returned_amount,
        "currency": returned_currency.upper(),
        "status": gateway_status.strip().lower(),
        "transaction_id": transaction_id,
        "paid_at": paid_at,
        "channel": channel,
        "verified_at": timezone.now(),
    }
