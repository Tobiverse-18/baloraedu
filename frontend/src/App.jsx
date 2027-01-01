
import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes, useParams } from 'react-router-dom';

/* Public and authentication pages */
const LandingPage = lazy(() => import('./pages/LandingPage/LandingPage'));
const LoginPage = lazy(() => import('./pages/LoginPage/LoginPage'));
const RegisterPage = lazy(() => import('./pages/RegisterPage/RegisterPage'));
const ForgotPasswordPage = lazy(() => import('./pages/ForgotPasswordPage/ForgotPasswordPage'));
const ResetPasswordPage = lazy(() => import('./pages/ResetPasswordPage/ResetPasswordPage'));

const PublicSchoolPage = lazy(() => import('./pages/PublicSchoolPage/PublicSchoolPage'));
const SchoolSelectionPage = lazy(() => import('./pages/SchoolSelectionPage/SchoolSelectionPage'));

/* Portal layouts */
const StaffPortalLayout = lazy(() => import('./components/StaffPortalLayout/StaffPortalLayout'));
const StudentPortalLayout = lazy(() => import('./components/StudentPortalLayout/StudentPortalLayout'));
const ParentPortalLayout = lazy(() => import('./components/ParentPortalLayout/ParentPortalLayout'));

/* Staff portal pages */
const SchoolWorkspacePage = lazy(() => import('./pages/SchoolWorkspacePage/SchoolWorkspacePage'));
const StudentsPage = lazy(() => import('./pages/StudentsPage/StudentsPage'));
const ParentsPage = lazy(() => import('./pages/ParentsPage/ParentsPage'));
const ClassEnrollmentPage = lazy(() => import('./pages/ClassEnrollmentPage/ClassEnrollmentPage'));
const AcademicSetupPage = lazy(() => import('./pages/AcademicSetupPage/AcademicSetupPage'));
const StaffManagementPage = lazy(() => import('./pages/StaffManagementPage/StaffManagementPage'));
const AttendancePage = lazy(() => import('./pages/AttendancePage/AttendancePage'));
const SchoolCalendarPage = lazy(() => import('./pages/SchoolCalendarPage/SchoolCalendarPage'));
const TimetablePage = lazy(() => import('./pages/TimetablePage/TimetablePage'));
const TimetableBuilderPage = lazy(() => import('./pages/TimetableBuilderPage/TimetableBuilderPage'));
const AssignmentsPage = lazy(() => import('./pages/AssignmentsPage/AssignmentsPage'));
const SchoolApplicationsPage = lazy(() => import('./pages/SchoolApplicationsPage/SchoolApplicationsPage'));

/* Student portal pages */
const StudentDashboardPage = lazy(() => import('./pages/StudentDashboardPage/StudentDashboardPage'));
const StudentTimetablePage = lazy(() => import('./pages/StudentTimetablePage/StudentTimetablePage'));
const StudentAttendancePage = lazy(() => import('./pages/StudentAttendancePage/StudentAttendancePage'));
const StudentProfilePage = lazy(() => import('./pages/StudentProfilePage/StudentProfilePage'));
const StudentAssignmentsPage = lazy(() => import('./pages/StudentAssignmentsPage/StudentAssignmentsPage'));

/* Parent portal pages */
const ParentDashboardPage = lazy(() => import('./pages/ParentDashboardPage/ParentDashboardPage'));
const MyChildrenPage = lazy(() => import('./pages/MyChildrenPage/MyChildrenPage'));
const ParentAttendancePage = lazy(() => import('./pages/ParentAttendancePage/ParentAttendancePage'));
const ParentTimetablePage = lazy(() => import('./pages/ParentTimetablePage/ParentTimetablePage'));
const ParentProfilePage = lazy(() => import('./pages/ParentProfilePage/ParentProfilePage'));

/* Invitation and application pages */
const AcceptInvitationPage = lazy(() => import('./pages/AcceptInvitationPage/AcceptInvitationPage'));
const MyApplicationsPage = lazy(() => import('./pages/MyApplicationsPage/MyApplicationsPage'));
const SchoolInvitationPage = lazy(() => import('./pages/SchoolInvitationPage/SchoolInvitationPage'));

/* Route guards remain eagerly available */
import PublicRoute from './routes/PublicRoute';
import ProtectedRoute from './routes/ProtectedRoute';
import SchoolRoleRoute from './routes/SchoolRoleRoute';

/* Student portal routes */

function StudentDashboardRoute() {
  const { schoolId } = useParams();

  return (
    <StudentPortalLayout schoolId={schoolId}>
      <StudentDashboardPage schoolId={schoolId} />
    </StudentPortalLayout>
  );
}

function StudentTimetableRoute() {
  const { schoolId } = useParams();

  return (
    <StudentPortalLayout schoolId={schoolId}>
      <StudentTimetablePage schoolId={schoolId} />
    </StudentPortalLayout>
  );
}

function StudentAttendanceRoute() {
  const { schoolId } = useParams();

  return (
    <StudentPortalLayout schoolId={schoolId}>
      <StudentAttendancePage schoolId={schoolId} />
    </StudentPortalLayout>
  );
}

function StudentProfileRoute() {
  const { schoolId } = useParams();

  return (
    <StudentPortalLayout schoolId={schoolId}>
      <StudentProfilePage schoolId={schoolId} />
    </StudentPortalLayout>
  );
}

function StudentAssignmentsRoute() {
  const { schoolId } = useParams();

  return (
    <StudentPortalLayout schoolId={schoolId}>
      <StudentAssignmentsPage schoolId={schoolId} />
    </StudentPortalLayout>
  );
}

/* Parent portal routes */

function ParentDashboardRoute() {
  const { schoolId } = useParams();

  return (
    <ParentPortalLayout schoolId={schoolId}>
      <ParentDashboardPage schoolId={schoolId} />
    </ParentPortalLayout>
  );
}

function ParentChildrenRoute() {
  const { schoolId } = useParams();

  return (
    <ParentPortalLayout schoolId={schoolId}>
      <MyChildrenPage schoolId={schoolId} />
    </ParentPortalLayout>
  );
}

function ParentAttendanceRoute() {
  const { schoolId } = useParams();

  return (
    <ParentPortalLayout schoolId={schoolId}>
      <ParentAttendancePage schoolId={schoolId} />
    </ParentPortalLayout>
  );
}

function ParentTimetableRoute() {
  const { schoolId } = useParams();

  return (
    <ParentPortalLayout schoolId={schoolId}>
      <ParentTimetablePage schoolId={schoolId} />
    </ParentPortalLayout>
  );
}

function ParentProfileRoute() {
  const { schoolId } = useParams();

  return (
    <ParentPortalLayout schoolId={schoolId}>
      <ParentProfilePage schoolId={schoolId} />
    </ParentPortalLayout>
  );
}

function App() {
  return (
    <Suspense
      fallback={
        <div className="app-page-loading">
          Loading BaloraEdu...
        </div>
      }
    >
      <Routes>
        {/* Public landing page */}
        <Route path="/" element={<LandingPage />} />

        {/* School-specific public pages */}
        <Route path="/:slug" element={<LoginPage schoolMode />} />

        <Route
          path="/:slug/register"
          element={<RegisterPage schoolMode />}
        />

        <Route
          path="/:slug/application"
          element={<PublicSchoolPage />}
        />

        {/* School invitations */}
        <Route
          path="/:slug/invitation"
          element={<SchoolInvitationPage />}
        />

        <Route
          path="/:slug/invitation/login"
          element={<LoginPage invitationMode />}
        />

        <Route
          path="/:slug/invitation/register"
          element={<RegisterPage invitationMode />}
        />

        {/* General authentication */}
        <Route element={<PublicRoute />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
        </Route>

        {/* Invitation acceptance */}
        <Route
          path="/accept-invitation"
          element={<AcceptInvitationPage />}
        />

        {/* Protected routes */}
        <Route element={<ProtectedRoute />}>
          <Route path="/schools" element={<SchoolSelectionPage />} />

          {/* Staff portal with persistent layout */}
          <Route element={<SchoolRoleRoute />}>
            <Route
              path="/schools/:schoolId"
              element={<StaffPortalLayout />}
            >
              <Route index element={<SchoolWorkspacePage />} />

              <Route path="students" element={<StudentsPage />} />
              <Route path="parents" element={<ParentsPage />} />
              <Route path="enrollments" element={<ClassEnrollmentPage />} />
              <Route path="academics" element={<AcademicSetupPage />} />
              <Route path="staff" element={<StaffManagementPage />} />
              <Route path="applications" element={<SchoolApplicationsPage />} />
              <Route path="attendance" element={<AttendancePage />} />
              <Route path="calendar" element={<SchoolCalendarPage />} />
              <Route path="timetable" element={<TimetablePage />} />

              <Route
                path="timetable/builder"
                element={<TimetableBuilderPage />}
              />

              <Route path="assignments" element={<AssignmentsPage />} />
            </Route>
          </Route>

          {/* Dedicated student portal */}
          <Route element={<SchoolRoleRoute studentOnly />}>
            <Route
              path="/schools/:schoolId/student"
              element={<StudentDashboardRoute />}
            />

            <Route
              path="/schools/:schoolId/student/timetable"
              element={<StudentTimetableRoute />}
            />

            <Route
              path="/schools/:schoolId/student/attendance"
              element={<StudentAttendanceRoute />}
            />

            <Route
              path="/schools/:schoolId/student/profile"
              element={<StudentProfileRoute />}
            />

            <Route
              path="/schools/:schoolId/student/assignments"
              element={<StudentAssignmentsRoute />}
            />
          </Route>

          {/* Dedicated parent portal */}
          <Route element={<SchoolRoleRoute parentOnly />}>
            <Route
              path="/schools/:schoolId/parent"
              element={<ParentDashboardRoute />}
            />

            <Route
              path="/schools/:schoolId/parent/children"
              element={<ParentChildrenRoute />}
            />

            <Route
              path="/schools/:schoolId/parent/attendance"
              element={<ParentAttendanceRoute />}
            />

            <Route
              path="/schools/:schoolId/parent/timetable"
              element={<ParentTimetableRoute />}
            />

            <Route
              path="/schools/:schoolId/parent/profile"
              element={<ParentProfileRoute />}
            />
          </Route>

          {/* Student and other membership applications */}
          <Route
            path="/my-applications"
            element={<MyApplicationsPage />}
          />
        </Route>

        {/* Fallback */}
        <Route
          path="*"
          element={<Navigate to="/" replace />}
        />
      </Routes>
    </Suspense>
  );
}

export default App;
