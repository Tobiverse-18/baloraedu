
import logging
import uuid
from datetime import timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.schools.models import School
from apps.subscriptions.models import (
    SchoolSubscription,
    SubscriptionEvent,
    SubscriptionPlan,
    SubscriptionSettings,
)

from .models import BillingInvoice, PlatformPayment
from .services import (
    PAYMENT_INITIALIZATION_CLAIM_TIMEOUT,
    PaystackError,
    initialize_paystack_transaction,
)


logger = logging.getLogger(__name__)


CURRENT_SUBSCRIPTION_STATUSES = [
    SchoolSubscription.Status.PENDING,
    SchoolSubscription.Status.TRIALING,
    SchoolSubscription.Status.ACTIVE,
    SchoolSubscription.Status.PAST_DUE,
    SchoolSubscription.Status.SUSPENDED,
]


def _get_configured_string(setting_name):
    """Read a string setting without trusting its configured type."""
    value = getattr(settings, setting_name, "")

    if not isinstance(value, str):
        return ""

    return value.strip()


def _get_callback_url():
    """Get the trusted callback URL from backend configuration."""
    callback_url = _get_configured_string(
        "PAYSTACK_CALLBACK_URL"
    )

    if not callback_url:
        frontend_url = _get_configured_string(
            "FRONTEND_URL"
        ).rstrip("/")

        if not frontend_url:
            raise PaystackError(
                "The payment callback URL is not configured."
            )

        callback_url = (
            f"{frontend_url}/billing/payment/callback/"
        )

    try:
        parsed = urlparse(callback_url)
        port = parsed.port
    except ValueError as exc:
        raise PaystackError(
            "The configured payment callback URL is invalid."
        ) from exc

    if (
        parsed.scheme not in ("https", "http")
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.fragment
        or port == 0
    ):
        raise PaystackError(
            "The configured payment callback URL is invalid."
        )

    if not settings.DEBUG and parsed.scheme != "https":
        raise PaystackError(
            "The payment callback URL must use HTTPS in production."
        )

    return callback_url


def _snapshot_plan(plan):
    """Return the plan details to snapshot on a subscription."""
    return {
        "plan": plan,
        "plan_name_snapshot": plan.name,
        "billing_interval_snapshot": plan.billing_interval,
        "price_amount": plan.price_amount,
        "currency": plan.currency.upper(),
        "student_limit": plan.student_limit,
    }


def _create_subscription(
    school,
    plan,
    user,
    status,
    **extra_fields,
):
    """Create a subscription using a snapshot of the selected plan."""
    return SchoolSubscription.objects.create(
        school=school,
        **_snapshot_plan(plan),
        status=status,
        created_by=user,
        **extra_fields,
    )


def _start_trial(
    school,
    plan,
    user,
    trial_duration_days,
):
    """Create a trial subscription and its audit events."""
    now = timezone.now()
    trial_end = now + timedelta(days=trial_duration_days)

    subscription = _create_subscription(
        school=school,
        plan=plan,
        user=user,
        status=SchoolSubscription.Status.TRIALING,
        trial_started_at=now,
        trial_ends_at=trial_end,
    )

    SubscriptionEvent.objects.create(
        school=school,
        subscription=subscription,
        event_type=SubscriptionEvent.EventType.SUBSCRIPTION_CREATED,
        description="A school subscription was created.",
        actor=user,
        metadata={
            "plan_id": str(plan.pk),
            "plan_name": plan.name,
            "trial": True,
        },
    )

    SubscriptionEvent.objects.create(
        school=school,
        subscription=subscription,
        event_type=SubscriptionEvent.EventType.TRIAL_STARTED,
        description=(
            f"A {trial_duration_days}-day subscription trial has started."
        ),
        actor=user,
        metadata={
            "trial_started_at": now.isoformat(),
            "trial_ends_at": trial_end.isoformat(),
            "trial_duration_days": trial_duration_days,
            "plan_id": str(plan.pk),
        },
    )

    return {
        "checkout_required": False,
        "trial_started": True,
        "subscription_id": str(subscription.pk),
        "subscription_status": subscription.status,
        "trial_started_at": now.isoformat(),
        "trial_ends_at": trial_end.isoformat(),
        "message": "Your subscription trial has started.",
    }


def _get_or_create_pending_invoice(school, subscription):
    """Return the existing pending invoice or create one."""
    invoice = (
        BillingInvoice.objects
        .filter(
            school=school,
            subscription=subscription,
            status=BillingInvoice.Status.PENDING,
        )
        .order_by("-created_at")
        .first()
    )

    if invoice:
        return invoice

    if subscription.price_amount < 1:
        raise PaystackError(
            "This plan has no payable amount. "
            "Contact the platform administrator."
        )

    return BillingInvoice.objects.create(
        school=school,
        subscription=subscription,
        description=(
            f"{subscription.plan_name_snapshot} subscription "
            f"({subscription.billing_interval_snapshot})."
        ),
        amount_due=subscription.price_amount,
        currency=subscription.currency,
        metadata={
            "plan_id": str(subscription.plan_id),
            "plan_name": subscription.plan_name_snapshot,
        },
    )


def _get_or_create_pending_payment(invoice):
    """Return an existing pending payment or create a new attempt."""
    payment = (
        PlatformPayment.objects
        .filter(
            invoice=invoice,
            provider=PlatformPayment.Provider.PAYSTACK,
            status=PlatformPayment.Status.PENDING,
        )
        .order_by("-created_at")
        .first()
    )

    if payment:
        return payment

    return PlatformPayment.objects.create(
        invoice=invoice,
        provider=PlatformPayment.Provider.PAYSTACK,
        reference=f"BALORA-{uuid.uuid4().hex.upper()}",
        amount=invoice.amount_due,
        currency=invoice.currency,
    )


def _claim_payment_initialization(payment):
    """
    Claim a pending payment for one checkout initialization request.

    An existing claim is respected until its lease expires. An expired
    claim can be replaced with a new token.
    """
    now = timezone.now()
    claim_expires_before = (
        now - PAYMENT_INITIALIZATION_CLAIM_TIMEOUT
    )

    locked_payment = (
        PlatformPayment.objects
        .select_for_update()
        .get(pk=payment.pk)
    )

    if locked_payment.status != PlatformPayment.Status.PENDING:
        raise PaystackError(
            "This payment is no longer available for checkout."
        )

    if locked_payment.authorization_url:
        return {
            "claimed": False,
            "payment": locked_payment,
            "reused": True,
        }

    if (
        locked_payment.initialization_token
        and locked_payment.initialization_started_at
        and locked_payment.initialization_started_at > claim_expires_before
    ):
        return {
            "claimed": False,
            "payment": locked_payment,
            "reused": False,
            "in_progress": True,
        }

    token = uuid.uuid4()

    locked_payment.initialization_token = token
    locked_payment.initialization_started_at = now

    locked_payment.save(
        update_fields=[
            "initialization_token",
            "initialization_started_at",
            "updated_at",
        ]
    )

    return {
        "claimed": True,
        "token": token,
        "payment": locked_payment,
        "reused": False,
    }


def _release_payment_initialization(payment_id, token):
    """
    Release a claim only when the supplied token still owns it.

    This prevents an older request from clearing a newer request's claim.
    """
    if not payment_id or not token:
        return

    with transaction.atomic():
        try:
            payment = (
                PlatformPayment.objects
                .select_for_update()
                .get(pk=payment_id)
            )
        except PlatformPayment.DoesNotExist:
            return

        if payment.initialization_token != token:
            return

        if payment.status != PlatformPayment.Status.PENDING:
            return

        payment.initialization_token = None
        payment.initialization_started_at = None

        payment.save(
            update_fields=[
                "initialization_token",
                "initialization_started_at",
                "updated_at",
            ]
        )


def _checkout_response(
    *,
    subscription,
    invoice,
    payment,
    authorization_url,
    reused_checkout,
):
    """Build the consistent checkout response returned to the API."""
    return {
        "checkout_required": True,
        "trial_started": False,
        "subscription_id": str(subscription.pk),
        "invoice_id": str(invoice.pk),
        "invoice_number": invoice.invoice_number,
        "payment_id": str(payment.pk),
        "payment_reference": payment.reference,
        "amount": payment.amount,
        "currency": payment.currency,
        "authorization_url": authorization_url,
        "reused_checkout": reused_checkout,
    }


def create_school_checkout(*, school_id, plan_id, user):
    """
    Start a school subscription trial or initialize Paystack checkout.

    The caller must authenticate and authorize the user first.

    The frontend supplies only the plan ID. All financial values and
    payment references are determined by the backend.
    """
    if not user or not user.is_authenticated:
        raise PaystackError("Authentication is required.")

    try:
        plan_id = uuid.UUID(str(plan_id))
    except (TypeError, ValueError, AttributeError) as exc:
        raise PaystackError(
            "A valid subscription plan is required."
        ) from exc

    payment = None
    initialization_token = None
    should_initialize = False
    initialization_in_progress = False

    with transaction.atomic():
        # Serialize checkout creation for this school on databases
        # that support SELECT FOR UPDATE, such as PostgreSQL.
        try:
            school = (
                School.objects
                .select_for_update()
                .get(pk=school_id)
            )
        except School.DoesNotExist as exc:
            raise PaystackError(
                "The requested school was not found."
            ) from exc

        try:
            plan = (
                SubscriptionPlan.objects
                .select_for_update()
                .get(
                    pk=plan_id,
                    is_active=True,
                )
            )
        except SubscriptionPlan.DoesNotExist as exc:
            raise PaystackError(
                "The selected subscription plan is unavailable."
            ) from exc

        if plan.price_amount < 1:
            raise PaystackError(
                "The selected plan does not have a valid payment amount."
            )

        current_subscription = (
            SchoolSubscription.objects
            .select_for_update()
            .filter(
                school=school,
                status__in=CURRENT_SUBSCRIPTION_STATUSES,
            )
            .first()
        )

        if current_subscription:
            if (
                current_subscription.status
                != SchoolSubscription.Status.PENDING
            ):
                raise PaystackError(
                    "This school already has a current subscription. "
                    "A separate renewal or plan-change process is required."
                )

            if current_subscription.plan_id != plan.pk:
                raise PaystackError(
                    "This school already has a pending checkout for another "
                    "plan. Resolve that checkout before selecting a different plan."
                )

            subscription = current_subscription

        else:
            subscription_settings = (
                SubscriptionSettings.objects
                .select_for_update()
                .filter(pk=1)
                .first()
            )

            trial_eligible = False

            if (
                subscription_settings
                and subscription_settings.trial_enabled
                and subscription_settings.automatically_start_trial
                and subscription_settings.trial_duration_days > 0
            ):
                trial_already_used = (
                    SchoolSubscription.objects.filter(
                        school=school,
                        trial_started_at__isnull=False,
                    ).exists()
                )

                trial_eligible = not trial_already_used

            if trial_eligible:
                return _start_trial(
                    school=school,
                    plan=plan,
                    user=user,
                    trial_duration_days=(
                        subscription_settings.trial_duration_days
                    ),
                )

            subscription = _create_subscription(
                school=school,
                plan=plan,
                user=user,
                status=SchoolSubscription.Status.PENDING,
            )

            SubscriptionEvent.objects.create(
                school=school,
                subscription=subscription,
                event_type=SubscriptionEvent.EventType.SUBSCRIPTION_CREATED,
                description="A school subscription was created.",
                actor=user,
                metadata={
                    "plan_id": str(plan.pk),
                    "plan_name": plan.name,
                    "trial": False,
                },
            )

        # A paid checkout requires an email. Trial activation does not.
        if not isinstance(user.email, str) or not user.email.strip():
            raise PaystackError(
                "Your account must have a valid email address before checkout."
            )

        # Validate the trusted callback configuration before claiming
        # the payment, so a configuration error cannot leave a claim.
        callback_url = _get_callback_url()

        invoice = _get_or_create_pending_invoice(
            school=school,
            subscription=subscription,
        )

        payment = _get_or_create_pending_payment(invoice)

        if payment.authorization_url:
            return _checkout_response(
                subscription=subscription,
                invoice=invoice,
                payment=payment,
                authorization_url=payment.authorization_url,
                reused_checkout=True,
            )

        claim = _claim_payment_initialization(payment)

        if claim.get("in_progress"):
            initialization_in_progress = True

        elif claim.get("reused"):
            return _checkout_response(
                subscription=subscription,
                invoice=invoice,
                payment=claim["payment"],
                authorization_url=claim["payment"].authorization_url,
                reused_checkout=True,
            )

        elif claim.get("claimed"):
            payment = claim["payment"]
            initialization_token = claim["token"]
            should_initialize = True

    if initialization_in_progress:
        raise PaystackError(
            "Checkout is already being initialized. "
            "Please wait a moment and try again."
        )

    if not should_initialize or not initialization_token:
        raise PaystackError(
            "Unable to initialize checkout. Please try again."
        )

    try:
        # Paystack requests happen outside database transactions.
        checkout = initialize_paystack_transaction(
            payment=payment,
            email=user.email.strip(),
            callback_url=callback_url,
            initialization_token=initialization_token,
        )

    except Exception:
        # Do not leave the payment locked after a failed request.
        # This helper only clears the claim if this request still owns it.
        try:
            _release_payment_initialization(
                payment.pk,
                initialization_token,
            )
        except Exception:
            logger.exception(
                "Failed to release a Paystack initialization claim "
                "for payment %s.",
                payment.pk,
            )

        raise

    return _checkout_response(
        subscription=subscription,
        invoice=invoice,
        payment=payment,
        authorization_url=checkout["authorization_url"],
        reused_checkout=False,
    )
