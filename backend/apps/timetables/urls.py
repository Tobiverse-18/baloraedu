
from django.urls import path

from .views import (
    TimetableListCreateView,
    TimetableDetailView,
    TimetableEntryCreateView,
    TimetableEntryDetailView,
    TimetablePublishView,
    TimetableReturnToDraftView,
    TimetablePeriodListCreateView,
    TimetablePeriodDetailView,
    ClassroomListCreateView,
    ClassroomDetailView,
)

urlpatterns = [
    path(
        "",
        TimetableListCreateView.as_view(),
        name="timetable-list-create",
    ),
    path(
        "periods/",
        TimetablePeriodListCreateView.as_view(),
        name="timetable-period-list-create",
    ),
    path(
        "periods/<uuid:period_id>/",
        TimetablePeriodDetailView.as_view(),
        name="timetable-period-detail",
    ),
    path(
        "classrooms/",
        ClassroomListCreateView.as_view(),
        name="classroom-list-create",
    ),
    path(
        "classrooms/<uuid:classroom_id>/",
        ClassroomDetailView.as_view(),
        name="classroom-detail",
    ),
    path(
        "<uuid:timetable_id>/",
        TimetableDetailView.as_view(),
        name="timetable-detail",
    ),
    path(
        "<uuid:timetable_id>/entries/",
        TimetableEntryCreateView.as_view(),
        name="timetable-entry-create",
    ),
    path(
        "<uuid:timetable_id>/entries/<uuid:entry_id>/",
        TimetableEntryDetailView.as_view(),
        name="timetable-entry-detail",
    ),
    path(
        "<uuid:timetable_id>/publish/",
        TimetablePublishView.as_view(),
        name="timetable-publish",
    ),
    path(
        "<uuid:timetable_id>/return-to-draft/",
        TimetableReturnToDraftView.as_view(),
        name="timetable-return-to-draft",
    ),
]
