
from django.shortcuts import get_object_or_404

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import (
    AcademicSession,
    AcademicTerm,
    SchoolClass,
    Subject,
)
from apps.staff.models import StaffProfile
from apps.students.models import Student, StudentEnrollment
from apps.timetables.models import Timetable

from .models import School
from .permissions import HasSchoolPermission
from .permission_registry import SchoolPermissions


class SchoolDashboardView(APIView):
    """
    Provides school-wide dashboard statistics.

    Access:
        Requires the school.view_settings permission.

    Security:
        Every school-owned query is explicitly scoped
        to the selected school.
    """

    permission_classes = [
        IsAuthenticated,
        HasSchoolPermission,
    ]

    required_school_permission = (
        SchoolPermissions.SCHOOL_VIEW_SETTINGS
    )

    def get(self, request, school_id):

        school = get_object_or_404(
            School,
            id=school_id,
            status=School.Status.ACTIVE,
        )

        current_session = AcademicSession.objects.filter(
            school_id=school.id,
            is_current=True,
        ).first()

        current_term = None

        if current_session:
            current_term = AcademicTerm.objects.filter(
                session_id=current_session.id,
                is_current=True,
            ).first()

        total_students = Student.objects.filter(
            school_id=school.id,
        ).count()

        active_students = Student.objects.filter(
            school_id=school.id,
            status=Student.Status.ACTIVE,
        ).count()

        current_enrollments = 0

        if current_session:
            current_enrollments = StudentEnrollment.objects.filter(
                school_id=school.id,
                session_id=current_session.id,
                status=StudentEnrollment.Status.ACTIVE,
            ).count()

        total_classes = SchoolClass.objects.filter(
            school_id=school.id,
        ).count()

        active_classes = SchoolClass.objects.filter(
            school_id=school.id,
            is_active=True,
        ).count()

        total_subjects = Subject.objects.filter(
            school_id=school.id,
        ).count()

        active_subjects = Subject.objects.filter(
            school_id=school.id,
            is_active=True,
        ).count()

        active_staff = StaffProfile.objects.filter(
            school_id=school.id,
            status=StaffProfile.Status.ACTIVE,
        ).count()

        teaching_staff = StaffProfile.objects.filter(
            school_id=school.id,
            status=StaffProfile.Status.ACTIVE,
            staff_type=StaffProfile.StaffType.TEACHING,
        ).count()

        non_teaching_staff = StaffProfile.objects.filter(
            school_id=school.id,
            status=StaffProfile.Status.ACTIVE,
            staff_type=StaffProfile.StaffType.NON_TEACHING,
        ).count()

        published_timetables = 0

        if current_term:
            published_timetables = Timetable.objects.filter(
                school_id=school.id,
                term_id=current_term.id,
                status=Timetable.Status.PUBLISHED,
            ).count()

        return Response({
            "school": {
                "id": str(school.id),
                "name": school.name,
                "slug": school.slug,
                "status": school.status,
            },
            "academic": {
                "current_session": (
                    {
                        "id": str(current_session.id),
                        "name": current_session.name,
                        "start_date": current_session.start_date,
                        "end_date": current_session.end_date,
                    }
                    if current_session else None
                ),
                "current_term": (
                    {
                        "id": str(current_term.id),
                        "name": current_term.name,
                        "term_number": current_term.term_number,
                        "start_date": current_term.start_date,
                        "end_date": current_term.end_date,
                    }
                    if current_term else None
                ),
            },
            "students": {
                "total": total_students,
                "active": active_students,
                "currently_enrolled": current_enrollments,
            },
            "classes": {
                "total": total_classes,
                "active": active_classes,
            },
            "subjects": {
                "total": total_subjects,
                "active": active_subjects,
            },
            "staff": {
                "total_active": active_staff,
                "teaching": teaching_staff,
                "non_teaching": non_teaching_staff,
            },
            "timetables": {
                "published_for_current_term": published_timetables,
            },
        })
