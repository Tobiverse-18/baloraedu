from django.urls import path

from apps.attendance.views import (
    AttendanceRosterView,
    AttendanceBulkMarkView,
    AttendanceHistoryView,
)


urlpatterns = [
    path(
        "roster/",
        AttendanceRosterView.as_view(),
        name="attendance-roster",
    ),
    path(
        "mark/",
        AttendanceBulkMarkView.as_view(),
        name="attendance-bulk-mark",
    ),
    path(
        "history/",
        AttendanceHistoryView.as_view(),
        name="attendance-history",
    ),
]