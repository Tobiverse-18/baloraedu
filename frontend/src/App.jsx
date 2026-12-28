
import { Navigate, Route, Routes } from 'react-router-dom';

import LandingPage from './pages/LandingPage/LandingPage';
import LoginPage from './pages/LoginPage/LoginPage';
import RegisterPage from './pages/RegisterPage/RegisterPage';
import ForgotPasswordPage from './pages/ForgotPasswordPage/ForgotPasswordPage';
import ResetPasswordPage from './pages/ResetPasswordPage/ResetPasswordPage';

import PublicSchoolPage from './pages/PublicSchoolPage/PublicSchoolPage';

import SchoolSelectionPage from './pages/SchoolSelectionPage/SchoolSelectionPage';
import SchoolWorkspacePage from './pages/SchoolWorkspacePage/SchoolWorkspacePage';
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

function App() {
  return (
    <Routes>
      {/* Public landing page */}
      <Route path="/" element={<LandingPage />} />

      {/* Public school profiles */}
      <Route
        path="/school/:slug"
        element={<PublicSchoolPage />}
      />

      {/* School-specific authentication */}
      <Route
        path="/school/:slug/login"
        element={<LoginPage schoolMode />}
      />

      <Route
        path="/school/:slug/invitation"
        element={<SchoolInvitationPage />}
      />

      <Route
        path="/school/:slug/invitation/login"
        element={<LoginPage invitationMode />}
      />

      <Route
        path="/school/:slug/invitation/register"
        element={<RegisterPage invitationMode />}
      />

      <Route
        path="/school/:slug/register"
        element={<RegisterPage schoolMode />}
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

      {/* Protected school workspace pages */}
      <Route element={<ProtectedRoute />}>
        <Route path="/schools" element={<SchoolSelectionPage />} />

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
