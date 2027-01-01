from django.urls import path

from apps.assignments.views import (
    AssignmentListCreateView,
    MyAssignmentsView,
)


urlpatterns = [
    path(
        "",
        AssignmentListCreateView.as_view(),
        name="assignment-list-create",
    ),
    path(
        "my/",
        MyAssignmentsView.as_view(),
        name="my-assignments",
    ),
]