
from django.urls import path

from apps.school_calendar.views import (
    SchoolCalendarListCreateView,
    SchoolCalendarDetailView,
    SchoolCalendarDayStatusView,
)

urlpatterns = [
    path(
        "",
        SchoolCalendarListCreateView.as_view(),
        name="school-calendar-list-create",
    ),
    path(
        "day-status/",
        SchoolCalendarDayStatusView.as_view(),
        name="school-calendar-day-status",
    ),
    path(
        "<uuid:event_id>/",
        SchoolCalendarDetailView.as_view(),
        name="school-calendar-detail",
    ),
]
