from django.contrib import admin

from .models import (
    BillingInvoice,
    PaymentWebhookEvent,
    PlatformPayment,
)


@admin.register(BillingInvoice)
class BillingInvoiceAdmin(admin.ModelAdmin):
    list_display = (
        "invoice_number",
        "school",
        "subscription",
        "amount_due",
        "currency",
        "status",
        "issued_at",
        "due_at",
    )

    list_filter = (
        "status",
        "currency",
        "issued_at",
    )

    search_fields = (
        "invoice_number",
        "school__name",
        "subscription__plan_name_snapshot",
    )

    readonly_fields = (
        "id",
        "invoice_number",
        "school",
        "subscription",
        "description",
        "amount_due",
        "currency",
        "issued_at",
        "due_at",
        "paid_at",
        "metadata",
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(PlatformPayment)
class PlatformPaymentAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "invoice",
        "provider",
        "amount",
        "currency",
        "status",
        "paid_at",
        "created_at",
    )

    list_filter = (
        "provider",
        "status",
        "currency",
        "created_at",
    )

    search_fields = (
        "reference",
        "gateway_transaction_id",
        "invoice__invoice_number",
        "invoice__school__name",
    )

    readonly_fields = (
        "id",
        "invoice",
        "provider",
        "reference",
        "gateway_transaction_id",
        "amount",
        "currency",
        "status",
        "authorization_url",
        "access_code",
        "channel",
        "paid_at",
        "gateway_response",
        "failure_reason",
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(PaymentWebhookEvent)
class PaymentWebhookEventAdmin(admin.ModelAdmin):
    list_display = (
        "provider",
        "event_type",
        "reference",
        "signature_valid",
        "processing_status",
        "received_at",
        "processed_at",
    )

    list_filter = (
        "provider",
        "event_type",
        "signature_valid",
        "processing_status",
        "received_at",
    )

    search_fields = (
        "reference",
        "event_hash",
        "event_type",
    )

    readonly_fields = (
        "id",
        "provider",
        "event_type",
        "event_hash",
        "reference",
        "signature_valid",
        "payload",
        "processing_status",
        "processing_error",
        "received_at",
        "processed_at",
    )

    ordering = ("-received_at",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser