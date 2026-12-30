
import { useCallback, useEffect, useState } from 'react';
import {
  GraduationCap,
  UserRound,
  Hash,
  CalendarDays,
  BookOpen,
  School,
  RefreshCw,
  AlertCircle,
  Clock3,
  Mail,
  Phone,
} from 'lucide-react';

import schoolService from '../../services/schoolService';
import './StudentDashboardPage.css';

function formatDate(value) {
  if (!value) return 'Not available';

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return 'Not available';

  return date.toLocaleDateString('en-NG', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });
}

function getErrorMessage(error) {
  const data = error.response?.data;

  if (typeof data?.detail === 'string') {
    return data.detail;
  }

  if (error.response?.status === 403) {
    return 'Your account does not have permission to access this student dashboard.';
  }

  if (error.response?.status === 404) {
    return 'Your student profile could not be found.';
  }

  return 'We could not load your dashboard. Please try again.';
}

function StudentDashboardPage({ schoolId }) {
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const data = await schoolService.getStudentDashboard(schoolId);

      setDashboard(data);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
      setDashboard(null);
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading) {
    return (
      <section className="student-dashboard-loading">
        <RefreshCw className="student-dashboard-spin" size={23} />
        <span>Loading your student dashboard...</span>
      </section>
    );
  }

  if (error) {
    return (
      <section className="student-dashboard-error">
        <div className="student-dashboard-error-icon">
          <AlertCircle size={23} />
        </div>

        <div className="student-dashboard-error-content">
          <h3>Dashboard unavailable</h3>
          <p>{error}</p>

          <button type="button" onClick={loadDashboard}>
            <RefreshCw size={16} />
            Try again
          </button>
        </div>
      </section>
    );
  }

  if (!dashboard?.student) return null;

  const student = dashboard.student;
  const session = dashboard.current_session;
  const term = dashboard.current_term;
  const enrollment = dashboard.current_enrollment;

  return (
    <div className="student-dashboard">
      <div className="student-dashboard-heading">
        <div>
          <span className="student-dashboard-eyebrow">
            STUDENT PORTAL
          </span>

          <h2>
            Welcome, {student.first_name}
          </h2>

          <p>
            Here's an overview of your student information and academic records.
          </p>
        </div>

        <button
          type="button"
          className="student-dashboard-refresh"
          onClick={loadDashboard}
          title="Refresh dashboard"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <section className="student-profile-card">
        <div className="student-profile-avatar">
          <GraduationCap size={30} />
        </div>

        <div className="student-profile-info">
          <h3>{student.full_name}</h3>
          <span>
            {student.status === 'active' ? 'Active student' : student.status}
          </span>
        </div>

        <div className="student-admission-number">
          <span>ADMISSION NUMBER</span>
          <strong>{student.admission_number || 'Not assigned'}</strong>
        </div>
      </section>

      <div className="student-dashboard-grid">
        <article className="student-dashboard-card">
          <div className="student-card-icon student-card-icon-class">
            <School size={21} />
          </div>

          <span>Current class</span>

          <strong>
            {enrollment?.class_name || 'Not enrolled'}
          </strong>

          <small>
            {enrollment ? 'Current session enrollment' : 'No active enrollment'}
          </small>
        </article>

        <article className="student-dashboard-card">
          <div className="student-card-icon student-card-icon-session">
            <CalendarDays size={21} />
          </div>

          <span>Academic session</span>

          <strong>
            {session?.name || 'Not available'}
          </strong>

          <small>
            {session
              ? `${formatDate(session.start_date)} – ${formatDate(session.end_date)}`
              : 'No current session'}
          </small>
        </article>

        <article className="student-dashboard-card">
          <div className="student-card-icon student-card-icon-term">
            <BookOpen size={21} />
          </div>

          <span>Current term</span>

          <strong>
            {term?.name || 'Not available'}
          </strong>

          <small>
            {term
              ? `Term ${term.term_number}`
              : 'No current term'}
          </small>
        </article>
      </div>

      <div className="student-dashboard-secondary">
        <article className="student-dashboard-panel">
          <div className="student-panel-heading">
            <div className="student-panel-icon">
              <UserRound size={20} />
            </div>

            <div>
              <h3>Personal information</h3>
              <p>Your registered student details</p>
            </div>
          </div>

          <div className="student-info-list">
            <div className="student-info-item">
              <span>Full name</span>
              <strong>{student.full_name}</strong>
            </div>

            <div className="student-info-item">
              <span>Date of birth</span>
              <strong>{formatDate(student.date_of_birth)}</strong>
            </div>

            <div className="student-info-item">
              <span>Gender</span>
              <strong>
                {student.gender
                  ? student.gender.charAt(0).toUpperCase() +
                    student.gender.slice(1)
                  : 'Not available'}
              </strong>
            </div>

            <div className="student-info-item">
              <span>Admission date</span>
              <strong>{formatDate(student.admission_date)}</strong>
            </div>

            <div className="student-info-item">
              <span>Email address</span>
              <strong>{student.email || 'Not provided'}</strong>
            </div>

            <div className="student-info-item">
              <span>Phone number</span>
              <strong>{student.phone_number || 'Not provided'}</strong>
            </div>
          </div>
        </article>

        <article className="student-dashboard-panel student-enrollment-panel">
          <div className="student-panel-heading">
            <div className="student-panel-icon">
              <Hash size={20} />
            </div>

            <div>
              <h3>Enrollment details</h3>
              <p>Your current class registration</p>
            </div>
          </div>

          {enrollment ? (
            <>
              <div className="student-enrollment-detail">
                <span>Class</span>
                <strong>{enrollment.class_name}</strong>
              </div>

              <div className="student-enrollment-detail">
                <span>Academic session</span>
                <strong>{enrollment.session_name}</strong>
              </div>

              <div className="student-enrollment-detail">
                <span>Enrollment date</span>
                <strong>{formatDate(enrollment.enrollment_date)}</strong>
              </div>

              <div className="student-enrollment-detail">
                <span>Enrollment status</span>
                <strong className="student-enrollment-status">
                  {enrollment.status}
                </strong>
              </div>

              <div className="student-enrollment-note">
                <Clock3 size={16} />
                <span>
                  Your enrollment information reflects your current academic session.
                </span>
              </div>
            </>
          ) : (
            <div className="student-empty-enrollment">
              <School size={25} />
              <strong>No current enrollment</strong>
              <span>
                Your class enrollment has not been recorded for the current session.
              </span>
            </div>
          )}
        </article>
      </div>
    </div>
  );
}

export default StudentDashboardPage;
