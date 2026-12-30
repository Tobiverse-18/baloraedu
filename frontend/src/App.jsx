
import { Navigate, Route, Routes, useParams } from 'react-router-dom';

import LandingPage from './pages/LandingPage/LandingPage';
import LoginPage from './pages/LoginPage/LoginPage';
import RegisterPage from './pages/RegisterPage/RegisterPage';
import ForgotPasswordPage from './pages/ForgotPasswordPage/ForgotPasswordPage';
import ResetPasswordPage from './pages/ResetPasswordPage/ResetPasswordPage';

import PublicSchoolPage from './pages/PublicSchoolPage/PublicSchoolPage';

import SchoolSelectionPage from './pages/SchoolSelectionPage/SchoolSelectionPage';
import SchoolWorkspacePage from './pages/SchoolWorkspacePage/SchoolWorkspacePage';
import StudentDashboardPage from './pages/StudentDashboardPage/StudentDashboardPage';
import StudentTimetablePage from './pages/StudentTimetablePage/StudentTimetablePage';
import StudentAttendancePage from './pages/StudentAttendancePage/StudentAttendancePage';

import StudentPortalLayout from './components/StudentPortalLayout/StudentPortalLayout';

import StudentsPage from './pages/StudentsPage/StudentsPage';
import ClassEnrollmentPage from './pages/ClassEnrollmentPage/ClassEnrollmentPage';
import AcademicSetupPage from './pages/AcademicSetupPage/AcademicSetupPage';
import StaffManagementPage from './pages/StaffManagementPage/StaffManagementPage';
import AttendancePage from './pages/AttendancePage/AttendancePage';
import SchoolCalendarPage from './pages/SchoolCalendarPage/SchoolCalendarPage';
import TimetablePage from './pages/TimetablePage/TimetablePage';
import TimetableBuilderPage from './pages/TimetableBuilderPage/TimetableBuilderPage';

import AcceptInvitationPage from './pages/AcceptInvitationPage/AcceptInvitationPage';
import MyApplicationsPage from './pages/MyApplicationsPage/MyApplicationsPage';
import SchoolApplicationsPage from './pages/SchoolApplicationsPage/SchoolApplicationsPage';
import SchoolInvitationPage from './pages/SchoolInvitationPage/SchoolInvitationPage';

import PublicRoute from './routes/PublicRoute';
import ProtectedRoute from './routes/ProtectedRoute';
import SchoolRoleRoute from './routes/SchoolRoleRoute';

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

function App() {
  return (
    <Routes>
      {/* Public landing page */}
      <Route path="/" element={<LandingPage />} />

      {/* School-specific public pages */}
      <Route
        path="/:slug"
        element={<LoginPage schoolMode />}
      />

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

        {/* Staff and school management routes */}
        <Route element={<SchoolRoleRoute />}>
          <Route
            path="/schools/:schoolId"
            element={<SchoolWorkspacePage />}
          />

          <Route
            path="/schools/:schoolId/students"
            element={<StudentsPage />}
          />

          <Route
            path="/schools/:schoolId/enrollments"
            element={<ClassEnrollmentPage />}
          />

          <Route
            path="/schools/:schoolId/academics"
            element={<AcademicSetupPage />}
          />

          <Route
            path="/schools/:schoolId/staff"
            element={<StaffManagementPage />}
          />

          <Route
            path="/schools/:schoolId/applications"
            element={<SchoolApplicationsPage />}
          />

          <Route
            path="/schools/:schoolId/attendance"
            element={<AttendancePage />}
          />

          <Route
            path="/schools/:schoolId/calendar"
            element={<SchoolCalendarPage />}
          />

          <Route
            path="/schools/:schoolId/timetable"
            element={<TimetablePage />}
          />

          <Route
            path="/schools/:schoolId/timetable/builder"
            element={<TimetableBuilderPage />}
          />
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
        </Route>

        {/* Student and other membership applications */}
        <Route
          path="/my-applications"
          element={<MyApplicationsPage />}
        />
      </Route>

      {/* Fallback */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
