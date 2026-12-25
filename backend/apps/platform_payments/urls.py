from django.urls import path

from .views import (
    SchoolCheckoutView,
    paystack_webhook,
)

app_name = "platform_payments"

urlpatterns = [
    path(
        "schools/<uuid:school_id>/checkout/",
        SchoolCheckoutView.as_view(),
        name="school-checkout",
    ),
    path(
        "paystack/webhook/",
        paystack_webhook,
        name="paystack-webhook",
    ),
]