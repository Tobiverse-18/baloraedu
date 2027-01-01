
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Users,
  UserRound,
  GraduationCap,
  School,
  Hash,
  CalendarDays,
  Phone,
  Mail,
  MapPin,
  BriefcaseBusiness,
  RefreshCw,
  AlertCircle,
  Heart,
  BookOpen,
  Clock3,
} from 'lucide-react';

import schoolService from '../../services/schoolService';
import './ParentDashboardPage.css';

function getList(data) {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  if (Array.isArray(data?.data)) return data.data;
  return [];
}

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

function formatLabel(value) {
  if (!value) return 'Not available';

  return String(value)
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function getErrorMessage(error) {
  const data = error.response?.data;

  if (typeof data?.detail === 'string') {
    return data.detail;
  }

  if (error.response?.status === 403) {
    return 'Your account does not have permission to access this parent dashboard.';
  }

  if (error.response?.status === 404) {
    return 'Your parent profile or school information could not be found.';
  }

  return 'We could not load your parent dashboard. Please try again.';
}

function ParentDashboardPage({ schoolId }) {
  const [dashboard, setDashboard] = useState({
    guardian: null,
    relationships: [],
    children: [],
    enrollments: [],
  });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const [
        guardianResponse,
        relationshipResponse,
        childrenResponse,
        enrollmentResponse,
      ] = await Promise.all([
        schoolService.getParentGuardianProfile(schoolId),
        schoolService.getParentGuardianRelationships(schoolId),
        schoolService.getParentChildren(schoolId),
        schoolService.getParentEnrollments(schoolId),
      ]);

      const guardians = getList(guardianResponse);

      setDashboard({
        guardian: guardians[0] || null,
        relationships: getList(relationshipResponse),
        children: getList(childrenResponse),
        enrollments: getList(enrollmentResponse),
      });
    } catch (requestError) {
      setError(getErrorMessage(requestError));

      setDashboard({
        guardian: null,
        relationships: [],
        children: [],
        enrollments: [],
      });
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const childrenWithDetails = useMemo(() => {
    const relationshipMap = new Map();

    dashboard.relationships.forEach((relationship) => {
      relationshipMap.set(String(relationship.student), relationship);
    });

    return dashboard.children.map((child) => ({
      ...child,
      relationship: relationshipMap.get(String(child.id)) || null,
      enrollments: dashboard.enrollments.filter(
        (enrollment) => String(enrollment.student) === String(child.id),
      ),
    }));
  }, [dashboard]);

  const activeChildren = dashboard.children.filter(
    (child) => child.status === 'active',
  ).length;

  if (loading) {
    return (
      <section className="parent-dashboard-loading">
        <RefreshCw className="parent-dashboard-spin" size={23} />
        <span>Loading your parent dashboard...</span>
      </section>
    );
  }

  if (error) {
    return (
      <section className="parent-dashboard-error">
        <div className="parent-dashboard-error-icon">
          <AlertCircle size={23} />
        </div>

        <div className="parent-dashboard-error-content">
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

  const guardian = dashboard.guardian;

  if (!guardian) {
    return (
      <div className="parent-dashboard">
        <div className="parent-dashboard-heading">
          <div>
            <span className="parent-dashboard-eyebrow">PARENT PORTAL</span>
            <h2>Parent profile unavailable</h2>
            <p>
              We could not find an active guardian profile linked to your account.
              Please contact the school.
            </p>
          </div>

          <button
            type="button"
            className="parent-dashboard-refresh"
            onClick={loadDashboard}
          >
            <RefreshCw size={16} />
            Refresh
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="parent-dashboard">
      <div className="parent-dashboard-heading">
        <div>
          <span className="parent-dashboard-eyebrow">PARENT PORTAL</span>

          <h2>Welcome, {guardian.first_name}</h2>

          <p>
            Here's an overview of your family information and your children's
            school records.
          </p>
        </div>

        <button
          type="button"
          className="parent-dashboard-refresh"
          onClick={loadDashboard}
          title="Refresh dashboard"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <section className="parent-profile-card">
        <div className="parent-profile-avatar">
          <UserRound size={30} />
        </div>

        <div className="parent-profile-info">
          <h3>
            {guardian.first_name} {guardian.last_name}
          </h3>

          <span>Parent / Guardian</span>
        </div>

        <div className="parent-profile-status">
          <span className="parent-status-dot" />
          {guardian.is_active ? 'Active profile' : 'Inactive profile'}
        </div>
      </section>

      <div className="parent-dashboard-stats">
        <article className="parent-stat-card">
          <div className="parent-stat-icon parent-stat-icon-children">
            <Users size={21} />
          </div>

          <span>Linked children</span>
          <strong>{dashboard.children.length}</strong>
          <small>Children connected to your profile</small>
        </article>

        <article className="parent-stat-card">
          <div className="parent-stat-icon parent-stat-icon-active">
            <GraduationCap size={21} />
          </div>

          <span>Active students</span>
          <strong>{activeChildren}</strong>
          <small>Children with active student status</small>
        </article>

        <article className="parent-stat-card">
          <div className="parent-stat-icon parent-stat-icon-enrollment">
            <BookOpen size={21} />
          </div>

          <span>Enrollments</span>
          <strong>{dashboard.enrollments.length}</strong>
          <small>Available enrollment records</small>
        </article>
      </div>

      <div className="parent-dashboard-main-grid">
        <section className="parent-dashboard-panel parent-children-panel">
          <div className="parent-panel-heading">
            <div className="parent-panel-icon">
              <Users size={20} />
            </div>

            <div>
              <h3>My children</h3>
              <p>Students linked to your guardian profile</p>
            </div>
          </div>

          {childrenWithDetails.length > 0 ? (
            <div className="parent-children-list">
              {childrenWithDetails.map((child) => {
                const latestEnrollment = child.enrollments[0];

                return (
                  <article
                    className="parent-child-card"
                    key={child.id}
                  >
                    <div className="parent-child-avatar">
                      <GraduationCap size={23} />
                    </div>

                    <div className="parent-child-content">
                      <div className="parent-child-heading">
                        <div>
                          <h4>{child.full_name}</h4>
                          <span>
                            {child.admission_number || 'Admission number not assigned'}
                          </span>
                        </div>

                        <span
                          className={`parent-child-status ${
                            child.status === 'active' ? 'is-active' : ''
                          }`}
                        >
                          {formatLabel(child.status)}
                        </span>
                      </div>

                      <div className="parent-child-details">
                        <span>
                          <School size={15} />
                          {child.current_class || 'Class not assigned'}
                        </span>

                        <span>
                          <Heart size={15} />
                          {child.relationship
                            ? formatLabel(child.relationship.relationship)
                            : 'Relationship not available'}
                        </span>
                      </div>

                      {latestEnrollment && (
                        <div className="parent-child-enrollment">
                          <CalendarDays size={15} />
                          <span>
                            {latestEnrollment.session_name || 'Academic session'}
                            {' · '}
                            {latestEnrollment.class_name || 'Class not available'}
                          </span>
                        </div>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          ) : (
            <div className="parent-empty-state">
              <Users size={28} />
              <strong>No linked children yet</strong>
              <span>
                Children linked to your guardian profile will appear here.
                Contact the school if you believe a child is missing.
              </span>
            </div>
          )}
        </section>

        <section className="parent-dashboard-panel parent-contact-panel">
          <div className="parent-panel-heading">
            <div className="parent-panel-icon">
              <UserRound size={20} />
            </div>

            <div>
              <h3>My information</h3>
              <p>Your registered guardian details</p>
            </div>
          </div>

          <div className="parent-info-list">
            <div className="parent-info-item">
              <span>
                <UserRound size={16} />
                Full name
              </span>
              <strong>
                {guardian.first_name} {guardian.last_name}
              </strong>
            </div>

            <div className="parent-info-item">
              <span>
                <Mail size={16} />
                Email address
              </span>
              <strong>{guardian.email || 'Not provided'}</strong>
            </div>

            <div className="parent-info-item">
              <span>
                <Phone size={16} />
                Phone number
              </span>
              <strong>{guardian.phone_number || 'Not provided'}</strong>
            </div>

            <div className="parent-info-item">
              <span>
                <Phone size={16} />
                Alternative phone
              </span>
              <strong>
                {guardian.alternative_phone_number || 'Not provided'}
              </strong>
            </div>

            <div className="parent-info-item">
              <span>
                <BriefcaseBusiness size={16} />
                Occupation
              </span>
              <strong>{guardian.occupation || 'Not provided'}</strong>
            </div>

            <div className="parent-info-item">
              <span>
                <MapPin size={16} />
                Address
              </span>
              <strong>{guardian.address || 'Not provided'}</strong>
            </div>
          </div>
        </section>
      </div>

      <section className="parent-dashboard-panel parent-enrollments-panel">
        <div className="parent-panel-heading">
          <div className="parent-panel-icon">
            <Hash size={20} />
          </div>

          <div>
            <h3>Enrollment records</h3>
            <p>Academic enrollment information for your children</p>
          </div>
        </div>

        {dashboard.enrollments.length > 0 ? (
          <div className="parent-enrollment-list">
            {dashboard.enrollments.map((enrollment) => (
              <article
                className="parent-enrollment-item"
                key={enrollment.id}
              >
                <div className="parent-enrollment-icon">
                  <GraduationCap size={19} />
                </div>

                <div className="parent-enrollment-content">
                  <strong>{enrollment.student_name || 'Student'}</strong>
                  <span>
                    {enrollment.class_name || 'Class not available'}
                    {' · '}
                    {enrollment.session_name || 'Session not available'}
                  </span>
                </div>

                <div className="parent-enrollment-meta">
                  <span className="parent-enrollment-date">
                    <Clock3 size={14} />
                    {formatDate(enrollment.enrollment_date)}
                  </span>

                  <span className="parent-enrollment-status">
                    {formatLabel(enrollment.status)}
                  </span>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className="parent-empty-state parent-enrollment-empty">
            <BookOpen size={27} />
            <strong>No enrollment records</strong>
            <span>
              Enrollment records for your children will appear here when
              available.
            </span>
          </div>
        )}
      </section>
    </div>
  );
}

export default ParentDashboardPage;
