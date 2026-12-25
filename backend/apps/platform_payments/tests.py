from unittest.mock import patch
from apps.platform_payments.confirmation import _add_one_month
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from apps.platform_payments.webhooks import InvalidWebhookRequest
from apps.schools.models import School
from apps.subscriptions.models import (
    SchoolSubscription,
    SubscriptionEvent,
    SubscriptionPlan,
)

from .models import PaymentWebhookEvent

from .confirmation import confirm_platform_payment
from .models import (
    BillingInvoice,
    PlatformPayment,
)
from .services import PaystackError


User = get_user_model()


class PlatformPaymentConfirmationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="payment-test@example.com",
            password="TestPassword123!",
        )

        self.school = School.objects.create(
            name="Payment Confirmation Test School",
            created_by=self.user,
        )

        self.plan = SubscriptionPlan.objects.create(
            name="Standard",
            code="payment-test-standard",
            description="Payment test plan",
            price_amount=250000,
            currency="NGN",
            billing_interval=SubscriptionPlan.BillingInterval.MONTHLY,
            student_limit=300,
        )

        self.subscription = SchoolSubscription.objects.create(
            school=self.school,
            plan=self.plan,
            status=SchoolSubscription.Status.PENDING,
            plan_name_snapshot=self.plan.name,
            billing_interval_snapshot=(
                SchoolSubscription.BillingInterval.MONTHLY
            ),
            price_amount=self.plan.price_amount,
            currency=self.plan.currency,
            student_limit=self.plan.student_limit,
            created_by=self.user,
        )

        self.invoice = BillingInvoice.objects.create(
            school=self.school,
            subscription=self.subscription,
            description="Standard monthly subscription",
            amount_due=250000,
            currency="NGN",
        )

        self.payment = PlatformPayment.objects.create(
            invoice=self.invoice,
            provider=PlatformPayment.Provider.PAYSTACK,
            reference="BALORA-TEST-REFERENCE-001",
            amount=250000,
            currency="NGN",
        )

        self.verified_payment = {
            "reference": self.payment.reference,
            "amount": 250000,
            "currency": "NGN",
            "status": "success",
            "transaction_id": 987654321,
            "paid_at": timezone.now().isoformat(),
            "channel": "card",
            "verified_at": timezone.now(),
        }

    @patch("apps.platform_payments.confirmation.verify_paystack_transaction")
    def test_successful_payment_activates_subscription(
        self,
        mock_verify,
    ):
        mock_verify.return_value = self.verified_payment

        result = confirm_platform_payment(self.payment.reference)

        self.payment.refresh_from_db()
        self.invoice.refresh_from_db()
        self.subscription.refresh_from_db()

        self.assertTrue(result["success"])
        self.assertFalse(result["already_processed"])

        self.assertEqual(
            self.payment.status,
            PlatformPayment.Status.SUCCESS,
        )

        self.assertEqual(
            self.invoice.status,
            BillingInvoice.Status.PAID,
        )

        self.assertEqual(
            self.subscription.status,
            SchoolSubscription.Status.ACTIVE,
        )

        self.assertIsNotNone(self.payment.paid_at)
        self.assertIsNotNone(self.invoice.paid_at)
        self.assertIsNotNone(self.subscription.started_at)
        self.assertIsNotNone(self.subscription.current_period_start)
        self.assertIsNotNone(self.subscription.current_period_end)

        self.assertEqual(
            self.payment.gateway_transaction_id,
            "987654321",
        )

        self.assertEqual(
            self.payment.channel,
            "card",
        )

        self.assertEqual(
            SubscriptionEvent.objects.filter(
                subscription=self.subscription,
                event_type=(
                    SubscriptionEvent.EventType.PAYMENT_CONFIRMED
                ),
            ).count(),
            1,
        )

        self.assertEqual(
            SubscriptionEvent.objects.filter(
                subscription=self.subscription,
                event_type=SubscriptionEvent.EventType.ACTIVATED,
            ).count(),
            1,
        )

    @patch("apps.platform_payments.confirmation.verify_paystack_transaction")
    def test_successful_payment_clears_trial_dates(
        self,
        mock_verify,
    ):
        now = timezone.now()

        self.subscription.status = SchoolSubscription.Status.TRIALING
        self.subscription.trial_started_at = now
        self.subscription.trial_ends_at = now + timezone.timedelta(days=7)
        self.subscription.save()

        mock_verify.return_value = self.verified_payment

        confirm_platform_payment(self.payment.reference)

        self.subscription.refresh_from_db()

        self.assertEqual(
            self.subscription.status,
            SchoolSubscription.Status.ACTIVE,
        )

        self.assertIsNone(self.subscription.trial_started_at)
        self.assertIsNone(self.subscription.trial_ends_at)

    @patch("apps.platform_payments.confirmation.verify_paystack_transaction")
    def test_successful_payment_renews_existing_subscription(
        self,
        mock_verify,
    ):
        now = timezone.now()
        existing_period_end = now + timedelta(days=10)

        self.subscription.status = SchoolSubscription.Status.ACTIVE
        self.subscription.started_at = now - timezone.timedelta(days=20)
        self.subscription.current_period_start = now - timezone.timedelta(days=20)
        self.subscription.current_period_end = existing_period_end
        self.subscription.save()

        mock_verify.return_value = self.verified_payment

        result = confirm_platform_payment(self.payment.reference)

        self.subscription.refresh_from_db()

        self.assertTrue(result["success"])

        self.assertEqual(
            self.subscription.status,
            SchoolSubscription.Status.ACTIVE,
        )

        self.assertEqual(
            self.subscription.current_period_start,
            existing_period_end,
        )

        self.assertEqual(
            self.subscription.current_period_end,
            _add_one_month(existing_period_end)
        )

        self.assertEqual(
            SubscriptionEvent.objects.filter(
                subscription=self.subscription,
                event_type=SubscriptionEvent.EventType.RENEWED,
            ).count(),
            1,
        )

    @patch("apps.platform_payments.confirmation.verify_paystack_transaction")
    def test_duplicate_confirmation_does_not_extend_subscription_twice(
        self,
        mock_verify,
    ):
        mock_verify.return_value = self.verified_payment

        first_result = confirm_platform_payment(self.payment.reference)

        self.subscription.refresh_from_db()
        original_period_end = self.subscription.current_period_end

        second_result = confirm_platform_payment(self.payment.reference)

        self.subscription.refresh_from_db()

        self.assertFalse(first_result["already_processed"])
        self.assertTrue(second_result["already_processed"])

        self.assertEqual(
            self.subscription.current_period_end,
            original_period_end,
        )

        self.assertEqual(
            SubscriptionEvent.objects.filter(
                subscription=self.subscription,
            ).count(),
            2,
        )

    @patch("apps.platform_payments.confirmation.verify_paystack_transaction")
    def test_failed_gateway_status_does_not_confirm_payment(
        self,
        mock_verify,
    ):
        failed_payment = {
            **self.verified_payment,
            "status": "failed",
        }

        mock_verify.return_value = failed_payment

        with self.assertRaises(PaystackError):
            confirm_platform_payment(self.payment.reference)

        self.payment.refresh_from_db()
        self.invoice.refresh_from_db()
        self.subscription.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            PlatformPayment.Status.PENDING,
        )

        self.assertEqual(
            self.invoice.status,
            BillingInvoice.Status.PENDING,
        )

        self.assertEqual(
            self.subscription.status,
            SchoolSubscription.Status.PENDING,
        )

        self.assertEqual(
            SubscriptionEvent.objects.filter(
                subscription=self.subscription,
            ).count(),
            0,
        )

    @patch("apps.platform_payments.confirmation.verify_paystack_transaction")
    def test_gateway_verification_error_does_not_confirm_payment(
        self,
        mock_verify,
    ):
        mock_verify.side_effect = PaystackError(
            "Unable to verify transaction."
        )

        with self.assertRaises(PaystackError):
            confirm_platform_payment(self.payment.reference)

        self.payment.refresh_from_db()
        self.invoice.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            PlatformPayment.Status.PENDING,
        )

        self.assertEqual(
            self.invoice.status,
            BillingInvoice.Status.PENDING,
        )

    @patch("apps.platform_payments.confirmation.verify_paystack_transaction")
    def test_mismatched_verified_amount_does_not_confirm_payment(
        self,
        mock_verify,
    ):
        mismatched_payment = {
            **self.verified_payment,
            "amount": 500000,
        }

        mock_verify.return_value = mismatched_payment

        with self.assertRaises(PaystackError):
            confirm_platform_payment(self.payment.reference)

        self.payment.refresh_from_db()
        self.invoice.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            PlatformPayment.Status.PENDING,
        )

        self.assertEqual(
            self.invoice.status,
            BillingInvoice.Status.PENDING,
        )

    @patch("apps.platform_payments.confirmation.verify_paystack_transaction")
    def test_mismatched_verified_currency_does_not_confirm_payment(
        self,
        mock_verify,
    ):
        mismatched_payment = {
            **self.verified_payment,
            "currency": "USD",
        }

        mock_verify.return_value = mismatched_payment

        with self.assertRaises(PaystackError):
            confirm_platform_payment(self.payment.reference)

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            PlatformPayment.Status.PENDING,
        )

    def test_successful_payment_cannot_be_reversed(self):
        self.payment.status = PlatformPayment.Status.SUCCESS
        self.payment.paid_at = timezone.now()
        self.payment.save()

        self.payment.status = PlatformPayment.Status.FAILED

        with self.assertRaises(ValidationError):
            self.payment.save()

    def test_paid_invoice_cannot_be_reopened(self):
        self.invoice.status = BillingInvoice.Status.PAID
        self.invoice.paid_at = timezone.now()
        self.invoice.save()

        self.invoice.status = BillingInvoice.Status.PENDING

        with self.assertRaises(ValidationError):
            self.invoice.save()


import hashlib
import hmac
import json

from django.test import override_settings

from apps.platform_payments.webhooks import (
    process_paystack_webhook,
    verify_paystack_webhook_signature,
)


@override_settings(PAYSTACK_SECRET_KEY="sk_test_balora_webhook_secret")
class PaystackWebhookTests(TestCase):

    def setUp(self):
        self.secret = "sk_test_balora_webhook_secret"

        self.payload = {
            "event": "charge.success",
            "data": {
                "reference": "BALORA-WEBHOOK-TEST-001",
                "amount": 250000,
                "currency": "NGN",
                "status": "success",
            },
        }

        self.raw_body = json.dumps(
            self.payload,
            separators=(",", ":"),
        ).encode("utf-8")

        self.signature = hmac.new(
            self.secret.encode("utf-8"),
            self.raw_body,
            hashlib.sha512,
        ).hexdigest()

    def test_valid_signature_is_accepted(self):
        result = verify_paystack_webhook_signature(
            self.raw_body,
            self.signature,
        )

        self.assertTrue(result)

    def test_invalid_signature_is_rejected(self):
        with self.assertRaises(PaystackError):
            verify_paystack_webhook_signature(
                self.raw_body,
                "invalid-signature",
            )

    def test_missing_signature_is_rejected(self):
        with self.assertRaises(PaystackError):
            verify_paystack_webhook_signature(
                self.raw_body,
                "",
            )

    def test_empty_request_body_is_rejected(self):
        with self.assertRaises(PaystackError):
            verify_paystack_webhook_signature(
                b"",
                self.signature,
            )

    def test_invalid_json_is_rejected_after_signature_check(self):
        raw_body = b"{invalid-json"

        signature = hmac.new(
            self.secret.encode("utf-8"),
            raw_body,
            hashlib.sha512,
        ).hexdigest()

        with self.assertRaises(PaystackError):
            process_paystack_webhook(
                raw_body,
                signature,
            )

    @patch(
        "apps.platform_payments.webhooks.confirm_platform_payment"
    )
    def test_successful_charge_is_processed(self, mock_confirm):
        mock_confirm.return_value = {
            "success": True,
            "already_processed": False,
            "reference": "BALORA-WEBHOOK-TEST-001",
        }

        result = process_paystack_webhook(
            self.raw_body,
            self.signature,
        )

        self.assertTrue(result["success"])
        self.assertFalse(result["duplicate"])

        self.assertEqual(
            result["processing_status"],
            PaymentWebhookEvent.ProcessingStatus.PROCESSED,
        )

        mock_confirm.assert_called_once_with(
            "BALORA-WEBHOOK-TEST-001"
        )

    @patch(
        "apps.platform_payments.webhooks.confirm_platform_payment"
    )
    def test_duplicate_delivery_is_not_processed_twice(
        self,
        mock_confirm,
    ):
        mock_confirm.return_value = {
            "success": True,
            "already_processed": False,
            "reference": "BALORA-WEBHOOK-TEST-001",
        }

        first_result = process_paystack_webhook(
            self.raw_body,
            self.signature,
        )

        second_result = process_paystack_webhook(
            self.raw_body,
            self.signature,
        )

        self.assertFalse(first_result["duplicate"])
        self.assertTrue(second_result["duplicate"])

        self.assertEqual(mock_confirm.call_count, 1)

        self.assertEqual(
            PaymentWebhookEvent.objects.filter(
                event_hash=hashlib.sha256(
                    self.raw_body
                ).hexdigest()
            ).count(),
            1,
        )

    def test_unrelated_event_is_ignored(self):
        payload = {
            "event": "transfer.success",
            "data": {
                "reference": "BALORA-TRANSFER-001",
            },
        }

        raw_body = json.dumps(
            payload,
            separators=(",", ":"),
        ).encode("utf-8")

        signature = hmac.new(
            self.secret.encode("utf-8"),
            raw_body,
            hashlib.sha512,
        ).hexdigest()

        result = process_paystack_webhook(
            raw_body,
            signature,
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["processing_status"],
            PaymentWebhookEvent.ProcessingStatus.IGNORED,
        )

    @patch(
        "apps.platform_payments.webhooks.confirm_platform_payment"
    )
    def test_failed_confirmation_is_recorded(self, mock_confirm):
        mock_confirm.side_effect = PaystackError(
            "Paystack verification failed."
        )

        with self.assertRaises(PaystackError):
            process_paystack_webhook(
                self.raw_body,
                self.signature,
            )

        event = PaymentWebhookEvent.objects.get(
            event_hash=hashlib.sha256(
                self.raw_body
            ).hexdigest()
        )

        self.assertEqual(
            event.processing_status,
            PaymentWebhookEvent.ProcessingStatus.FAILED,
        )

        self.assertIn(
            "Paystack verification failed.",
            event.processing_error,
        )



class PaystackWebhookViewTests(TestCase):
    webhook_url = "/api/platform-payments/paystack/webhook/"

    def test_successful_webhook_returns_200(self):
        with patch(
            "apps.platform_payments.views.process_paystack_webhook"
        ) as mocked_processor:
            mocked_processor.return_value = {
                "success": True,
                "duplicate": False,
                "processing_status": "processed",
            }

            response = self.client.post(
                self.webhook_url,
                data=b'{"event":"charge.success","data":{"reference":"TEST-001"}}',
                content_type="application/json",
                HTTP_X_PAYSTACK_SIGNATURE="valid-signature",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "success")
        mocked_processor.assert_called_once()

        call_kwargs = mocked_processor.call_args.kwargs
        self.assertEqual(
            call_kwargs["raw_body"],
            b'{"event":"charge.success","data":{"reference":"TEST-001"}}',
        )
        self.assertEqual(
            call_kwargs["signature"],
            "valid-signature",
        )

    def test_invalid_webhook_returns_400(self):
        with patch(
            "apps.platform_payments.views.process_paystack_webhook",
            side_effect=InvalidWebhookRequest("Invalid signature"),
        ):
            response = self.client.post(
                self.webhook_url,
                data=b'{"event":"charge.success"}',
                content_type="application/json",
                HTTP_X_PAYSTACK_SIGNATURE="invalid-signature",
            )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["status"], "error")
        self.assertNotIn(
            "Invalid signature",
            response.content.decode(),
        )

    def test_processing_failure_returns_500(self):
        with patch(
            "apps.platform_payments.views.process_paystack_webhook",
            side_effect=RuntimeError("Internal test failure"),
        ):
            response = self.client.post(
                self.webhook_url,
                data=b'{"event":"charge.success"}',
                content_type="application/json",
                HTTP_X_PAYSTACK_SIGNATURE="valid-signature",
            )

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["status"], "error")
        self.assertNotIn(
            "Internal test failure",
            response.content.decode(),
        )

    def test_get_request_is_rejected(self):
        with patch(
            "apps.platform_payments.views.process_paystack_webhook"
        ) as mocked_processor:
            response = self.client.get(self.webhook_url)

        self.assertEqual(response.status_code, 405)
        mocked_processor.assert_not_called()

    def test_paystack_verification_failure_returns_503(self):
        with patch(
            "apps.platform_payments.views.process_paystack_webhook",
            side_effect=PaystackError("Paystack verification unavailable"),
        ):
            response = self.client.post(
                self.webhook_url,
                data=b'{"event":"charge.success"}',
                content_type="application/json",
                HTTP_X_PAYSTACK_SIGNATURE="valid-signature",
            )

        self.assertEqual(response.status_code, 503)
        self.assertNotIn(
            "Paystack verification unavailable",
            response.content.decode(),
        )


from django.test import override_settings

from apps.platform_payments.checkout import create_school_checkout
from apps.subscriptions.models import SubscriptionSettings


class SchoolCheckoutServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="checkout-test@example.com",
            password="TestPassword123!",
        )

        self.school = School.objects.create(
            name="Checkout Test School",
            created_by=self.user,
        )

        self.plan = SubscriptionPlan.objects.create(
            name="Checkout Standard",
            code="checkout-standard",
            description="Checkout test plan",
            price_amount=250000,
            currency="NGN",
            billing_interval=SubscriptionPlan.BillingInterval.MONTHLY,
            student_limit=300,
        )

    def test_eligible_school_starts_trial_automatically(self):
        SubscriptionSettings.objects.create(
            pk=1,
            trial_enabled=True,
            trial_duration_days=14,
            automatically_start_trial=True,
        )

        result = create_school_checkout(
            school_id=self.school.pk,
            plan_id=self.plan.pk,
            user=self.user,
        )

        subscription = SchoolSubscription.objects.get(
            school=self.school,
        )

        self.assertTrue(result["trial_started"])
        self.assertFalse(result["checkout_required"])

        self.assertEqual(
            subscription.status,
            SchoolSubscription.Status.TRIALING,
        )

        self.assertIsNotNone(subscription.trial_started_at)
        self.assertIsNotNone(subscription.trial_ends_at)

        self.assertEqual(
            subscription.trial_ends_at - subscription.trial_started_at,
            timedelta(days=14),
        )

        self.assertEqual(
            SubscriptionEvent.objects.filter(
                subscription=subscription,
                event_type=SubscriptionEvent.EventType.TRIAL_STARTED,
            ).count(),
            1,
        )

        self.assertFalse(
            BillingInvoice.objects.filter(
                school=self.school,
            ).exists()
        )

        self.assertFalse(
            PlatformPayment.objects.filter(
                invoice__school=self.school,
            ).exists()
        )

    def test_school_cannot_receive_a_second_trial(self):
        SubscriptionSettings.objects.create(
            pk=1,
            trial_enabled=True,
            trial_duration_days=14,
            automatically_start_trial=True,
        )

        previous_start = timezone.now() - timedelta(days=40)
        previous_end = previous_start + timedelta(days=14)

        SchoolSubscription.objects.create(
            school=self.school,
            plan=self.plan,
            status=SchoolSubscription.Status.EXPIRED,
            plan_name_snapshot=self.plan.name,
            billing_interval_snapshot=(
                SchoolSubscription.BillingInterval.MONTHLY
            ),
            price_amount=self.plan.price_amount,
            currency=self.plan.currency,
            student_limit=self.plan.student_limit,
            trial_started_at=previous_start,
            trial_ends_at=previous_end,
            created_by=self.user,
        )

        with override_settings(
            PAYSTACK_CALLBACK_URL=(
                "https://baloraedu.example.com/billing/payment/callback/"
            ),
            DEBUG=False,
        ):
            with patch(
                "apps.platform_payments.checkout.initialize_paystack_transaction"
            ) as mock_initialize:

                mock_initialize.return_value = {
                    "reference": "BALORA-CHECKOUT-001",
                    "authorization_url": (
                        "https://checkout.paystack.com/example"
                    ),
                    "access_code": "access-example",
                }

                result = create_school_checkout(
                    school_id=self.school.pk,
                    plan_id=self.plan.pk,
                    user=self.user,
                )

        self.assertFalse(result["trial_started"])
        self.assertTrue(result["checkout_required"])

        subscription = SchoolSubscription.objects.get(
            school=self.school,
            status=SchoolSubscription.Status.PENDING,
        )

        self.assertIsNone(subscription.trial_started_at)
        self.assertEqual(
            BillingInvoice.objects.filter(
                school=self.school,
            ).count(),
            1,
        )

        mock_initialize.assert_called_once()

    def test_existing_active_subscription_blocks_new_checkout(self):
        SchoolSubscription.objects.create(
            school=self.school,
            plan=self.plan,
            status=SchoolSubscription.Status.ACTIVE,
            plan_name_snapshot=self.plan.name,
            billing_interval_snapshot=(
                SchoolSubscription.BillingInterval.MONTHLY
            ),
            price_amount=self.plan.price_amount,
            currency=self.plan.currency,
            student_limit=self.plan.student_limit,
            started_at=timezone.now(),
            current_period_start=timezone.now(),
            current_period_end=timezone.now() + timedelta(days=30),
            created_by=self.user,
        )

        with self.assertRaises(PaystackError):
            create_school_checkout(
                school_id=self.school.pk,
                plan_id=self.plan.pk,
                user=self.user,
            )

        self.assertEqual(
            SchoolSubscription.objects.filter(
                school=self.school,
            ).count(),
            1,
        )

        self.assertFalse(
            BillingInvoice.objects.filter(
                school=self.school,
            ).exists()
        )

    def test_inactive_plan_is_rejected(self):
        self.plan.is_active = False
        self.plan.save()

        with self.assertRaises(PaystackError):
            create_school_checkout(
                school_id=self.school.pk,
                plan_id=self.plan.pk,
                user=self.user,
            )

        self.assertFalse(
            SchoolSubscription.objects.filter(
                school=self.school,
            ).exists()
        )

    @override_settings(
        PAYSTACK_CALLBACK_URL=(
            "https://baloraedu.example.com/billing/payment/callback/"
        ),
        DEBUG=False,
    )
    @patch(
        "apps.platform_payments.checkout.initialize_paystack_transaction"
    )
    def test_paid_checkout_uses_database_plan_amount_and_trusted_callback(
        self,
        mock_initialize,
    ):
        mock_initialize.return_value = {
            "reference": "BALORA-CHECKOUT-002",
            "authorization_url": (
                "https://checkout.paystack.com/example"
            ),
            "access_code": "access-example",
        }

        result = create_school_checkout(
            school_id=self.school.pk,
            plan_id=self.plan.pk,
            user=self.user,
        )

        subscription = SchoolSubscription.objects.get(
            school=self.school,
        )

        invoice = BillingInvoice.objects.get(
            school=self.school,
        )

        payment = PlatformPayment.objects.get(
            invoice=invoice,
        )

        self.assertTrue(result["checkout_required"])
        self.assertFalse(result["trial_started"])

        self.assertEqual(
            subscription.status,
            SchoolSubscription.Status.PENDING,
        )

        self.assertEqual(invoice.amount_due, self.plan.price_amount)
        self.assertEqual(payment.amount, self.plan.price_amount)

        self.assertEqual(
            result["authorization_url"],
            "https://checkout.paystack.com/example",
        )

        self.assertEqual(
            result["payment_reference"],
            payment.reference,
        )

        mock_initialize.assert_called_once()

        call_kwargs = mock_initialize.call_args.kwargs

        self.assertEqual(
            call_kwargs["callback_url"],
            "https://baloraedu.example.com/billing/payment/callback/",
        )

        self.assertEqual(
            call_kwargs["email"],
            self.user.email,
        )

    @override_settings(
        PAYSTACK_CALLBACK_URL=(
            "https://baloraedu.example.com/billing/payment/callback/"
        ),
        DEBUG=False,
    )
    @patch(
        "apps.platform_payments.checkout.initialize_paystack_transaction"
    )
    def test_repeated_checkout_reuses_existing_initialized_payment(
        self,
        mock_initialize,
    ):
        subscription = SchoolSubscription.objects.create(
            school=self.school,
            plan=self.plan,
            status=SchoolSubscription.Status.PENDING,
            plan_name_snapshot=self.plan.name,
            billing_interval_snapshot=(
                SchoolSubscription.BillingInterval.MONTHLY
            ),
            price_amount=self.plan.price_amount,
            currency=self.plan.currency,
            student_limit=self.plan.student_limit,
            created_by=self.user,
        )

        invoice = BillingInvoice.objects.create(
            school=self.school,
            subscription=subscription,
            description="Existing pending checkout",
            amount_due=self.plan.price_amount,
            currency=self.plan.currency,
        )

        payment = PlatformPayment.objects.create(
            invoice=invoice,
            provider=PlatformPayment.Provider.PAYSTACK,
            reference="BALORA-EXISTING-CHECKOUT",
            amount=invoice.amount_due,
            currency=invoice.currency,
        )

        payment.authorization_url = (
            "https://checkout.paystack.com/existing"
        )
        payment.access_code = "existing-access-code"
        payment.save(
            update_fields=[
                "authorization_url",
                "access_code",
                "updated_at",
            ]
        )

        result = create_school_checkout(
            school_id=self.school.pk,
            plan_id=self.plan.pk,
            user=self.user,
        )

        self.assertTrue(result["checkout_required"])
        self.assertTrue(result["reused_checkout"])

        self.assertEqual(
            result["payment_reference"],
            "BALORA-EXISTING-CHECKOUT",
        )

        self.assertEqual(
            result["authorization_url"],
            "https://checkout.paystack.com/existing",
        )

        self.assertEqual(
            SchoolSubscription.objects.filter(
                school=self.school,
            ).count(),
            1,
        )

        self.assertEqual(
            BillingInvoice.objects.filter(
                school=self.school,
            ).count(),
            1,
        )

        self.assertEqual(
            PlatformPayment.objects.filter(
                invoice=invoice,
            ).count(),
            1,
        )

        mock_initialize.assert_not_called()

    @override_settings(
        PAYSTACK_CALLBACK_URL=(
            "https://baloraedu.example.com/billing/payment/callback/"
        ),
        DEBUG=False,
    )
    @patch(
        "apps.platform_payments.checkout.initialize_paystack_transaction"
    )
    def test_paystack_failure_does_not_activate_subscription(
        self,
        mock_initialize,
    ):
        mock_initialize.side_effect = PaystackError(
            "Paystack is temporarily unavailable."
        )

        with self.assertRaises(PaystackError):
            create_school_checkout(
                school_id=self.school.pk,
                plan_id=self.plan.pk,
                user=self.user,
            )

        subscription = SchoolSubscription.objects.get(
            school=self.school,
        )

        invoice = BillingInvoice.objects.get(
            school=self.school,
        )

        payment = PlatformPayment.objects.get(
            invoice=invoice,
        )

        self.assertEqual(
            subscription.status,
            SchoolSubscription.Status.PENDING,
        )

        self.assertEqual(
            invoice.status,
            BillingInvoice.Status.PENDING,
        )

        self.assertEqual(
            payment.status,
            PlatformPayment.Status.PENDING,
        )

        self.assertFalse(payment.authorization_url)

        self.assertFalse(
            SubscriptionEvent.objects.filter(
                subscription=subscription,
                event_type=SubscriptionEvent.EventType.ACTIVATED,
            ).exists()
        )

from rest_framework.test import APIClient
from rest_framework import status
from apps.schools.models import SchoolMembership
from apps.subscriptions.models import SubscriptionPlan
from unittest.mock import patch


class SchoolCheckoutAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.owner = User.objects.create_user(
            email="checkoutowner@test.com",
            password="TestPassword123!",
            first_name="Checkout",
            last_name="Owner",
        )

        self.school = School.objects.create(
            name="Checkout API Test School",
            status=School.Status.ACTIVE,
            created_by=self.owner,
        )

        self.membership = SchoolMembership.objects.create(
            school=self.school,
            user=self.owner,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.plan = SubscriptionPlan.objects.create(
            name="Checkout Test Plan",
            code="checkout-test-plan",
            price_amount=500000,
            student_limit=100,
            is_active=True,
        )

        self.url = (
            f"/api/platform-payments/schools/"
            f"{self.school.id}/checkout/"
        )

        self.checkout_result = {
            "authorization_url": "https://checkout.paystack.com/test",
            "reference": "BAL-TEST-CHECKOUT-001",
        }

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    @patch("apps.platform_payments.views.create_school_checkout")
    def test_school_owner_can_initiate_checkout(self, mock_checkout):
        mock_checkout.return_value = self.checkout_result

        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_checkout.assert_called_once()

    def test_school_admin_cannot_initiate_checkout(self):
        self.membership.role = SchoolMembership.Role.SCHOOL_ADMIN
        self.membership.save()

        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_principal_cannot_initiate_checkout(self):
        self.membership.role = SchoolMembership.Role.PRINCIPAL
        self.membership.save()

        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_accountant_cannot_initiate_checkout(self):
        self.membership.role = SchoolMembership.Role.ACCOUNTANT
        self.membership.save()

        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_teacher_cannot_initiate_checkout(self):
        self.membership.role = SchoolMembership.Role.TEACHER
        self.membership.save()

        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_parent_cannot_initiate_checkout(self):
        self.membership.role = SchoolMembership.Role.PARENT
        self.membership.save()

        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_student_cannot_initiate_checkout(self):
        self.membership.role = SchoolMembership.Role.STUDENT
        self.membership.save()

        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_owner_of_another_school_cannot_initiate_checkout(self):
        another_owner = User.objects.create_user(
            email="anothercheckoutowner@test.com",
            password="TestPassword123!",
            first_name="Another",
            last_name="Owner",
        )

        another_school = School.objects.create(
            name="Another Checkout School",
            status=School.Status.ACTIVE,
            created_by=another_owner,
        )

        SchoolMembership.objects.create(
            school=another_school,
            user=another_owner,
            role=SchoolMembership.Role.SCHOOL_OWNER,
            status=SchoolMembership.Status.ACTIVE,
        )

        self.authenticate(another_owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_suspended_owner_membership_cannot_initiate_checkout(self):
        self.membership.status = SchoolMembership.Status.SUSPENDED
        self.membership.save()

        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_inactive_user_cannot_initiate_checkout(self):
        self.owner.is_active = False
        self.owner.save()

        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    @patch("apps.platform_payments.views.create_school_checkout")
    def test_platform_superuser_can_initiate_checkout(self, mock_checkout):
        superuser = User.objects.create_superuser(
            email="platformadmin@test.com",
            password="TestPassword123!",
        )

        mock_checkout.return_value = self.checkout_result

        self.authenticate(superuser)

        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_checkout.assert_called_once()

    def test_unauthenticated_user_cannot_initiate_checkout(self):
        response = self.client.post(
            self.url,
            {"plan_id": str(self.plan.id)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_invalid_plan_id_is_rejected(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {"plan_id": "not-a-valid-uuid"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_missing_plan_id_is_rejected(self):
        self.authenticate(self.owner)

        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )