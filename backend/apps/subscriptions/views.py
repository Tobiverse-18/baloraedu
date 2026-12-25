from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .models import (
    SchoolSubscription,
    SubscriptionEvent,
    SubscriptionPlan,
    SubscriptionSettings,
)
from .permissions import (
    IsPlatformSuperAdmin,
    IsPlatformSuperAdminOrSchoolOwner,
)
from .serializers import (
    SchoolSubscriptionSerializer,
    SubscriptionEventSerializer,
    SubscriptionPlanSerializer,
    SubscriptionSettingsSerializer,
)


# =========================================================
# PUBLIC PLAN LISTING
# =========================================================

class ActiveSubscriptionPlanListView(generics.ListAPIView):
    """
    Returns active subscription plans to authenticated users.

    Schools can view available plans before choosing a subscription.
    """

    serializer_class = SubscriptionPlanSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SubscriptionPlan.objects.filter(
            is_active=True
        ).order_by("display_order", "name")


# =========================================================
# PLATFORM ADMIN: SUBSCRIPTION PLANS
# =========================================================

class AdminSubscriptionPlanListCreateView(generics.ListCreateAPIView):
    """
    Allows the platform Super Admin to list and create plans.
    """

    serializer_class = SubscriptionPlanSerializer
    permission_classes = [IsPlatformSuperAdmin]

    def get_queryset(self):
        return SubscriptionPlan.objects.all().order_by(
            "display_order",
            "name",
        )


class AdminSubscriptionPlanDetailView(generics.RetrieveUpdateAPIView):
    """
    Allows the platform Super Admin to retrieve and update plans.

    Plans can be archived by setting is_active=False.
    """

    serializer_class = SubscriptionPlanSerializer
    permission_classes = [IsPlatformSuperAdmin]
    queryset = SubscriptionPlan.objects.all()
    lookup_field = "id"


# =========================================================
# PLATFORM ADMIN: SUBSCRIPTION SETTINGS
# =========================================================

class AdminSubscriptionSettingsView(generics.RetrieveUpdateAPIView):
    """
    Allows the platform Super Admin to view and update
    global trial and grace-period settings.
    """

    serializer_class = SubscriptionSettingsSerializer
    permission_classes = [IsPlatformSuperAdmin]

    def get_object(self):
        return SubscriptionSettings.get_solo()

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


# =========================================================
# SCHOOL OWNER: OWN SCHOOL SUBSCRIPTION
# =========================================================

class SchoolSubscriptionDetailView(generics.RetrieveAPIView):
    """
    Allows an active school owner to view their school's
    most recent subscription.

    Platform Super Admins can also access this endpoint.
    """

    serializer_class = SchoolSubscriptionSerializer
    permission_classes = [IsPlatformSuperAdminOrSchoolOwner]

    def get_object(self):
        school_id = self.kwargs["school_id"]

        subscription = get_object_or_404(
            SchoolSubscription.objects.select_related(
                "school",
                "plan",
            ).filter(
                school_id=school_id,
            ).order_by("-created_at"),
        )

        self.check_object_permissions(self.request, subscription)

        return subscription


# =========================================================
# PLATFORM ADMIN: SCHOOL SUBSCRIPTION
# =========================================================

class AdminSchoolSubscriptionDetailView(generics.RetrieveAPIView):
    """
    Allows the platform Super Admin to inspect the most recent
    subscription belonging to a particular school.
    """

    serializer_class = SchoolSubscriptionSerializer
    permission_classes = [IsPlatformSuperAdmin]

    def get_object(self):
        school_id = self.kwargs["school_id"]

        return get_object_or_404(
            SchoolSubscription.objects.select_related(
                "school",
                "plan",
            ).filter(
                school_id=school_id,
            ).order_by("-created_at"),
        )


# =========================================================
# PLATFORM ADMIN: SUBSCRIPTION AUDIT EVENTS
# =========================================================

class AdminSubscriptionEventListView(generics.ListAPIView):
    """
    Allows the platform Super Admin to inspect subscription
    audit events across Balora Edu.

    An optional school_id query parameter filters the results.
    """

    serializer_class = SubscriptionEventSerializer
    permission_classes = [IsPlatformSuperAdmin]

    def get_queryset(self):
        queryset = SubscriptionEvent.objects.select_related(
            "school",
            "subscription",
            "actor",
        ).all()

        school_id = self.request.query_params.get("school_id")

        if school_id:
            queryset = queryset.filter(school_id=school_id)

        return queryset.order_by("-created_at")