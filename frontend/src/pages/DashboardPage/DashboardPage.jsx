
import { useCallback, useEffect, useState } from 'react';
import {
  Users,
  GraduationCap,
  BookOpen,
  BriefcaseBusiness,
  UserRoundCheck,
  CalendarDays,
  RefreshCw,
  AlertCircle,
  Clock3,
  School,
} from 'lucide-react';

import schoolService from '../../services/schoolService';
import './DashboardPage.css';

const statistics = [
  {
    key: 'students',
    label: 'Total students',
    value: (data) => data.students?.total,
    detail: (data) => `${data.students?.active ?? 0} active students`,
    icon: GraduationCap,
  },
  {
    key: 'classes',
    label: 'Active classes',
    value: (data) => data.classes?.active,
    detail: (data) => `${data.classes?.total ?? 0} total classes`,
    icon: School,
  },
  {
    key: 'subjects',
    label: 'Active subjects',
    value: (data) => data.subjects?.active,
    detail: (data) => `${data.subjects?.total ?? 0} total subjects`,
    icon: BookOpen,
  },
  {
    key: 'staff',
    label: 'Active staff',
    value: (data) => data.staff?.total_active,
    detail: (data) =>
      `${data.staff?.teaching ?? 0} teaching · ${data.staff?.non_teaching ?? 0} non-teaching`,
    icon: Users,
  },
];

function formatDate(value) {
  if (!value) return 'Not available';

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return 'Not available';
  }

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
    return 'Your account does not have permission to view these dashboard statistics.';
  }

  if (error.response?.status === 404) {
    return 'The dashboard could not be found for this school.';
  }

  return 'We could not load your dashboard. Please try again.';
}

function DashboardPage({ schoolId }) {
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const data = await schoolService.getDashboard(schoolId);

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
      <section className="dashboard-loading">
        <RefreshCw className="dashboard-spin" size={23} />
        <span>Loading your school statistics...</span>
      </section>
    );
  }

  if (error) {
    return (
      <section className="dashboard-error">
        <div className="dashboard-error-icon">
          <AlertCircle size={23} />
        </div>

        <div className="dashboard-error-content">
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

  if (!dashboard) return null;

  const session = dashboard.academic?.current_session;
  const term = dashboard.academic?.current_term;

  return (
    <div className="dashboard-overview">
      <div className="dashboard-section-heading">
        <div>
          <h2>School performance</h2>
          <p>A live overview of your school's records.</p>
        </div>

        <button
          type="button"
          className="dashboard-refresh-button"
          onClick={loadDashboard}
          title="Refresh dashboard"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <div className="dashboard-stat-grid">
        {statistics.map((item) => {
          const Icon = item.icon;
          const value = item.value(dashboard);
          const detail = item.detail(dashboard);

          return (
            <article className="dashboard-stat-card" key={item.key}>
              <div className="dashboard-stat-top">
                <span>{item.label}</span>

                <div className={`dashboard-stat-icon dashboard-icon-${item.key}`}>
                  <Icon size={21} />
                </div>
              </div>

              <strong className="dashboard-stat-value">
                {(value ?? 0).toLocaleString()}
              </strong>

              <span className="dashboard-stat-detail">
                {detail}
              </span>
            </article>
          );
        })}
      </div>

      <div className="dashboard-secondary-grid">
        <article className="dashboard-panel dashboard-academic-panel">
          <div className="dashboard-panel-heading">
            <div className="dashboard-panel-icon">
              <CalendarDays size={20} />
            </div>

            <div>
              <h3>Academic calendar</h3>
              <p>Your current academic period</p>
            </div>
          </div>

          <div className="dashboard-academic-item">
            <span>Current session</span>
            <strong>{session?.name || 'No current session'}</strong>

            {session && (
              <small>
                {formatDate(session.start_date)} – {formatDate(session.end_date)}
              </small>
            )}
          </div>

          <div className="dashboard-academic-divider" />

          <div className="dashboard-academic-item">
            <span>Current term</span>
            <strong>{term?.name || 'No current term'}</strong>

            {term && (
              <small>
                {formatDate(term.start_date)} – {formatDate(term.end_date)}
              </small>
            )}
          </div>
        </article>

        <article className="dashboard-panel dashboard-enrollment-panel">
          <div className="dashboard-panel-heading">
            <div className="dashboard-panel-icon">
              <UserRoundCheck size={20} />
            </div>

            <div>
              <h3>Student enrollment</h3>
              <p>Current academic session</p>
            </div>
          </div>

          <div className="dashboard-enrollment-number">
            {(dashboard.students?.currently_enrolled ?? 0).toLocaleString()}
          </div>

          <span className="dashboard-enrollment-label">
            Currently enrolled students
          </span>

          <div className="dashboard-enrollment-note">
            <Clock3 size={15} />
            <span>
              Based on active enrollments in the current session.
            </span>
          </div>
        </article>
      </div>

      <article className="dashboard-panel dashboard-timetable-panel">
        <div className="dashboard-panel-heading">
          <div className="dashboard-panel-icon">
            <BriefcaseBusiness size={20} />
          </div>

          <div>
            <h3>Timetable overview</h3>
            <p>Published schedules for the current term</p>
          </div>
        </div>

        <div className="dashboard-timetable-count">
          {(dashboard.timetables?.published_for_current_term ?? 0).toLocaleString()}
          <span>
            published timetable(s)
          </span>
        </div>
      </article>
    </div>
  );
}

export default DashboardPage;
