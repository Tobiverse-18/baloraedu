from .models import SchoolMembership
from .permission_registry import SchoolPermissions


# Default feature permissions assigned to each school role.
ROLE_PERMISSIONS = {

    SchoolMembership.Role.SCHOOL_OWNER: {
        SchoolPermissions.SCHOOL_VIEW_SETTINGS,
        SchoolPermissions.SCHOOL_MANAGE_SETTINGS,

        SchoolPermissions.STAFF_VIEW,
        SchoolPermissions.STAFF_MANAGE,

        SchoolPermissions.STUDENTS_VIEW,
        SchoolPermissions.STUDENTS_MANAGE,

        SchoolPermissions.GUARDIANS_VIEW,
        SchoolPermissions.GUARDIANS_MANAGE,

        SchoolPermissions.ACADEMICS_VIEW,
        SchoolPermissions.ACADEMICS_MANAGE,

        SchoolPermissions.ATTENDANCE_VIEW,
        SchoolPermissions.ATTENDANCE_MANAGE,

        SchoolPermissions.CALENDAR_VIEW,
        SchoolPermissions.CALENDAR_MANAGE,

        SchoolPermissions.EXAMS_VIEW,
        SchoolPermissions.EXAMS_MANAGE,

        SchoolPermissions.ASSIGNMENTS_VIEW,
        SchoolPermissions.ASSIGNMENTS_MANAGE,

        SchoolPermissions.FEES_VIEW,
        SchoolPermissions.FEES_MANAGE,

        SchoolPermissions.ACCOUNTING_VIEW,
        SchoolPermissions.ACCOUNTING_MANAGE,

        SchoolPermissions.TIMETABLES_VIEW,
        SchoolPermissions.TIMETABLES_MANAGE,

        SchoolPermissions.SUBSCRIPTION_MANAGE,
    },

    SchoolMembership.Role.SCHOOL_ADMIN: {
        SchoolPermissions.SCHOOL_VIEW_SETTINGS,
        SchoolPermissions.SCHOOL_MANAGE_SETTINGS,

        SchoolPermissions.STAFF_VIEW,
        SchoolPermissions.STAFF_DIRECTORY_VIEW,
        SchoolPermissions.STAFF_MANAGE,

        SchoolPermissions.STUDENTS_VIEW,
        SchoolPermissions.STUDENTS_MANAGE,

        SchoolPermissions.GUARDIANS_VIEW,
        SchoolPermissions.GUARDIANS_MANAGE,

        SchoolPermissions.ACADEMICS_VIEW,
        SchoolPermissions.ACADEMICS_MANAGE,

        SchoolPermissions.ATTENDANCE_VIEW,
        SchoolPermissions.ATTENDANCE_MANAGE,

        SchoolPermissions.CALENDAR_VIEW,
        SchoolPermissions.CALENDAR_MANAGE,

        SchoolPermissions.EXAMS_VIEW,
        SchoolPermissions.EXAMS_MANAGE,

        SchoolPermissions.ASSIGNMENTS_VIEW,
        SchoolPermissions.ASSIGNMENTS_MANAGE,

        SchoolPermissions.FEES_VIEW,
        SchoolPermissions.FEES_MANAGE,

        SchoolPermissions.ACCOUNTING_VIEW,
        SchoolPermissions.ACCOUNTING_MANAGE,

        SchoolPermissions.TIMETABLES_VIEW,
        SchoolPermissions.TIMETABLES_MANAGE,
    },

    SchoolMembership.Role.PRINCIPAL: {
        SchoolPermissions.SCHOOL_VIEW_SETTINGS,

        SchoolPermissions.STAFF_VIEW,
        SchoolPermissions.STAFF_DIRECTORY_VIEW,

        SchoolPermissions.STUDENTS_VIEW,
        SchoolPermissions.STUDENTS_MANAGE,

        SchoolPermissions.GUARDIANS_VIEW,
        SchoolPermissions.GUARDIANS_MANAGE,

        SchoolPermissions.ACADEMICS_VIEW,
        SchoolPermissions.ACADEMICS_MANAGE,

        SchoolPermissions.ATTENDANCE_VIEW,
        SchoolPermissions.ATTENDANCE_MANAGE,

        SchoolPermissions.CALENDAR_VIEW,
        SchoolPermissions.CALENDAR_MANAGE,

        SchoolPermissions.EXAMS_VIEW,
        SchoolPermissions.EXAMS_MANAGE,

        SchoolPermissions.ASSIGNMENTS_VIEW,
        SchoolPermissions.ASSIGNMENTS_MANAGE,

        SchoolPermissions.FEES_VIEW,

        SchoolPermissions.ACCOUNTING_VIEW,

        SchoolPermissions.TIMETABLES_VIEW,
        SchoolPermissions.TIMETABLES_MANAGE,
    },

    SchoolMembership.Role.ACCOUNTANT: {
        SchoolPermissions.STUDENTS_VIEW,
        SchoolPermissions.STUDENTS_MANAGE,
        SchoolPermissions.TIMETABLES_VIEW,
        SchoolPermissions.GUARDIANS_VIEW,
        SchoolPermissions.GUARDIANS_MANAGE,
        SchoolPermissions.ACADEMICS_VIEW,
        SchoolPermissions.STAFF_DIRECTORY_VIEW,

        SchoolPermissions.CALENDAR_VIEW,

        SchoolPermissions.ASSIGNMENTS_VIEW,
        SchoolPermissions.ASSIGNMENTS_MANAGE,

        SchoolPermissions.FEES_VIEW,
        SchoolPermissions.FEES_MANAGE,

        SchoolPermissions.ACCOUNTING_VIEW,
        SchoolPermissions.ACCOUNTING_MANAGE,
    },

    SchoolMembership.Role.TEACHER: {
        SchoolPermissions.STUDENTS_VIEW,
        SchoolPermissions.STUDENTS_MANAGE,
        SchoolPermissions.ACADEMICS_VIEW,
        SchoolPermissions.STAFF_DIRECTORY_VIEW,

        SchoolPermissions.GUARDIANS_VIEW,
        SchoolPermissions.GUARDIANS_MANAGE,

        SchoolPermissions.ATTENDANCE_VIEW,
        SchoolPermissions.ATTENDANCE_MANAGE,

        SchoolPermissions.CALENDAR_VIEW,

        SchoolPermissions.EXAMS_VIEW,
        SchoolPermissions.EXAMS_MANAGE,

        SchoolPermissions.ASSIGNMENTS_VIEW,
        SchoolPermissions.ASSIGNMENTS_MANAGE,

        SchoolPermissions.TIMETABLES_VIEW,
    },

    SchoolMembership.Role.STAFF: {
        SchoolPermissions.CALENDAR_VIEW,
        SchoolPermissions.STAFF_DIRECTORY_VIEW,
        SchoolPermissions.STUDENTS_VIEW,
        SchoolPermissions.STUDENTS_MANAGE,
        SchoolPermissions.TIMETABLES_VIEW,
        SchoolPermissions.ACADEMICS_VIEW,

        SchoolPermissions.GUARDIANS_VIEW,
        SchoolPermissions.GUARDIANS_MANAGE,

        SchoolPermissions.ASSIGNMENTS_VIEW,
        SchoolPermissions.ASSIGNMENTS_MANAGE,
    },

    SchoolMembership.Role.PARENT: {
        SchoolPermissions.STUDENTS_VIEW,
        SchoolPermissions.ACADEMICS_VIEW,

        SchoolPermissions.ATTENDANCE_VIEW,
        SchoolPermissions.CALENDAR_VIEW,

        SchoolPermissions.EXAMS_VIEW,
        SchoolPermissions.FEES_VIEW,

        SchoolPermissions.TIMETABLES_VIEW,
    },

    SchoolMembership.Role.STUDENT: {
        SchoolPermissions.STUDENTS_VIEW,
        SchoolPermissions.ACADEMICS_VIEW,

        SchoolPermissions.ATTENDANCE_VIEW,
        SchoolPermissions.CALENDAR_VIEW,

        SchoolPermissions.EXAMS_VIEW,
        SchoolPermissions.FEES_VIEW,

        SchoolPermissions.TIMETABLES_VIEW,
    },
}


# Additional leadership roles inherit Principal permissions.
ROLE_PERMISSIONS[SchoolMembership.Role.HEADMASTER] = (
    ROLE_PERMISSIONS[SchoolMembership.Role.PRINCIPAL].copy()
)

ROLE_PERMISSIONS[SchoolMembership.Role.HEADMISTRESS] = (
    ROLE_PERMISSIONS[SchoolMembership.Role.PRINCIPAL].copy()
)

ROLE_PERMISSIONS[SchoolMembership.Role.HEAD_OF_SCHOOL] = (
    ROLE_PERMISSIONS[SchoolMembership.Role.PRINCIPAL].copy()
)

ROLE_PERMISSIONS[SchoolMembership.Role.VICE_PRINCIPAL] = (
    ROLE_PERMISSIONS[SchoolMembership.Role.PRINCIPAL].copy()
)


# IT Administrators receive full operational permissions,
# but not subscription management or ownership privileges.
ROLE_PERMISSIONS[SchoolMembership.Role.IT_ADMINISTRATOR] = (
    ROLE_PERMISSIONS[SchoolMembership.Role.SCHOOL_ADMIN].copy()
)