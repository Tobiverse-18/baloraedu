
import logging

from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.subscriptions.permissions import (
    IsPlatformSuperAdminOrSchoolOwner,
)

from .checkout import create_school_checkout
from .serializers import SchoolCheckoutSerializer
from .services import PaystackError
from .webhooks import (
    InvalidWebhookRequest,
    process_paystack_webhook,
)


logger = logging.getLogger(__name__)

# Paystack charge webhooks are small JSON payloads.
# Reject unexpectedly large requests to limit resource consumption.
MAX_WEBHOOK_BODY_SIZE = 256 * 1024


class SchoolCheckoutView(APIView):
    """
    Start a subscription trial or initialize a Paystack checkout.

    Access is restricted to an active school owner or platform
    superuser by the configured permission class.
    """

    permission_classes = [
        IsPlatformSuperAdminOrSchoolOwner,
    ]

    def post(self, request, school_id):
        serializer = SchoolCheckoutSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        try:
            result = create_school_checkout(
                school_id=school_id,
                plan_id=serializer.validated_data["plan_id"],
                user=request.user,
            )

            response_status = (
                status.HTTP_200_OK
                if (
                    result.get("reused_checkout")
                    or result.get("trial_started")
                )
                else status.HTTP_201_CREATED
            )

            return Response(
                {
                    "status": "success",
                    "message": result.get(
                        "message",
                        (
                            "Subscription trial started."
                            if result.get("trial_started")
                            else "Checkout initialized successfully."
                        ),
                    ),
                    "data": result,
                },
                status=response_status,
            )

        except PaystackError:
            # Do not expose raw gateway responses or internal
            # configuration details to the API consumer.
            logger.exception(
                "Paystack checkout initialization failed. "
                "School ID: %s",
                school_id,
            )

            return Response(
                {
                    "status": "error",
                    "message": (
                        "Our payment service is temporarily unavailable. "
                        "Please try again shortly."
                    ),
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        except Exception:
            logger.exception(
                "Unexpected error while creating school checkout. "
                "School ID: %s",
                school_id,
            )

            return Response(
                {
                    "status": "error",
                    "message": (
                        "We could not initialize checkout. "
                        "Please try again."
                    ),
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


def _webhook_error_response(message, response_status):
    return JsonResponse(
        {
            "status": "error",
            "message": message,
        },
        status=response_status,
    )


@csrf_exempt
@require_POST
def paystack_webhook(request):
    """
    Receive and process Paystack webhook notifications.

    Security:
    - POST requests only.
    - CSRF exempt because Paystack is an external service.
    - HMAC-SHA512 signature verification happens in the
      webhook processing service.
    - Request body size is restricted.
    - Raw internal exceptions are never returned to Paystack.
    - Retryable failures receive a server error response.
    """

    # ---------------------------------------------------------
    # 1. Reject oversized requests using Content-Length first.
    # ---------------------------------------------------------
    content_length = request.META.get("CONTENT_LENGTH", "")

    try:
        if content_length and int(content_length) > MAX_WEBHOOK_BODY_SIZE:
            return _webhook_error_response(
                "Webhook payload is too large.",
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )
    except (TypeError, ValueError):
        # The actual body-size check below remains authoritative.
        pass

    # ---------------------------------------------------------
    # 2. Read the raw request body safely.
    # ---------------------------------------------------------
    try:
        raw_body = request.body

    except RequestDataTooBig:
        return _webhook_error_response(
            "Webhook payload is too large.",
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        )

    if len(raw_body) > MAX_WEBHOOK_BODY_SIZE:
        return _webhook_error_response(
            "Webhook payload is too large.",
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        )

    signature = request.headers.get(
        "x-paystack-signature",
        "",
    )

    # ---------------------------------------------------------
    # 3. Verify and process the webhook.
    # ---------------------------------------------------------
    try:
        result = process_paystack_webhook(
            raw_body=raw_body,
            signature=signature,
        )

        return JsonResponse(
            {
                "status": "success",
                "message": "Webhook received.",
                "data": result,
            },
            status=status.HTTP_200_OK,
        )

    except InvalidWebhookRequest:
        # Invalid signatures and malformed payloads should not
        # be retried as though they were temporary failures.
        logger.warning(
            "Rejected invalid Paystack webhook request."
        )

        return _webhook_error_response(
            "Invalid webhook request.",
            status.HTTP_400_BAD_REQUEST,
        )

    except PaystackError:
        # Paystack verification or configuration failure.
        # A server response encourages Paystack to retry.
        logger.exception(
            "Paystack webhook verification failed."
        )

        return _webhook_error_response(
            "Payment verification is temporarily unavailable.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    except Exception:
        logger.exception(
            "Unexpected Paystack webhook processing failure."
        )

        return _webhook_error_response(
            "Webhook processing failed. Please retry.",
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
