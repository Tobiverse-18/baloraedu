from django.urls import path

from .views import (
    ActiveSubscriptionPlanListView,
    AdminSchoolSubscriptionDetailView,
    AdminSubscriptionEventListView,
    AdminSubscriptionPlanDetailView,
    AdminSubscriptionPlanListCreateView,
    AdminSubscriptionSettingsView,
    SchoolSubscriptionDetailView,
)


urlpatterns = [
    # Available plans
    path(
        "plans/",
        ActiveSubscriptionPlanListView.as_view(),
        name="active-subscription-plans",
    ),

    # Platform Super Admin: plans
    path(
        "admin/plans/",
        AdminSubscriptionPlanListCreateView.as_view(),
        name="admin-subscription-plans",
    ),
    path(
        "admin/plans/<uuid:id>/",
        AdminSubscriptionPlanDetailView.as_view(),
        name="admin-subscription-plan-detail",
    ),

    # Platform Super Admin: global settings
    path(
        "admin/settings/",
        AdminSubscriptionSettingsView.as_view(),
        name="admin-subscription-settings",
    ),

    # School owner: own school's latest subscription
    path(
        "schools/<uuid:school_id>/",
        SchoolSubscriptionDetailView.as_view(),
        name="school-subscription-detail",
    ),

    # Platform Super Admin: a school's latest subscription
    path(
        "admin/schools/<uuid:school_id>/",
        AdminSchoolSubscriptionDetailView.as_view(),
        name="admin-school-subscription-detail",
    ),

    # Platform Super Admin: audit events
    path(
        "admin/events/",
        AdminSubscriptionEventListView.as_view(),
        name="admin-subscription-events",
    ),
]