
from django.urls import path

from .views import (
    AcademicSessionListCreateView,
    AcademicSessionDetailView,
    AcademicTermListCreateView,
    AcademicTermDetailView,
    ClassLevelListCreateView,
    ClassLevelDetailView,
    SchoolClassListCreateView,
    SchoolClassDetailView,
)

urlpatterns = [
    path(
        "sessions/",
        AcademicSessionListCreateView.as_view(),
        name="academic-session-list-create",
    ),
    path(
        "sessions/<uuid:session_id>/",
        AcademicSessionDetailView.as_view(),
        name="academic-session-detail",
    ),
    path(
        "terms/",
        AcademicTermListCreateView.as_view(),
        name="academic-term-list-create",
    ),
    path(
        "terms/<uuid:term_id>/",
        AcademicTermDetailView.as_view(),
        name="academic-term-detail",
    ),
    path(
        "class-levels/",
        ClassLevelListCreateView.as_view(),
        name="class-level-list-create",
    ),
    path(
        "class-levels/<uuid:class_level_id>/",
        ClassLevelDetailView.as_view(),
        name="class-level-detail",
    ),
    path(
        "classes/",
        SchoolClassListCreateView.as_view(),
        name="school-class-list-create",
    ),
    path(
        "classes/<uuid:class_id>/",
        SchoolClassDetailView.as_view(),
        name="school-class-detail",
    ),
]
