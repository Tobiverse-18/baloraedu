
import { useEffect, useMemo, useState } from 'react';

import { useParentChild } from '../../context/ParentChildContext';
import enrollmentService from '../../services/enrollmentService';
import attendanceService from '../../services/attendanceService';

import './ParentAttendancePage.css';

function getList(response) {
  if (Array.isArray(response)) return response;
  if (Array.isArray(response?.results)) return response.results;
  return [];
}

function getLocalDate() {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');

  return `${year}-${month}-${day}`;
}

function shiftDate(dateString, days) {
  const date = new Date(`${dateString}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function formatDate(dateString, options = {}) {
  if (!dateString) return '—';

  return new Date(`${dateString}T00:00:00`).toLocaleDateString(
    'en-GB',
    {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      ...options,
    }
  );
}

function formatWeekday(dateString) {
  if (!dateString) return '';

  return new Date(`${dateString}T00:00:00`).toLocaleDateString(
    'en-GB',
    { weekday: 'long' }
  );
}

function getStatusLabel(status) {
  const labels = {
    present: 'Present',
    absent: 'Absent',
    late: 'Late',
    excused: 'Excused',
    unrecorded: 'Not recorded',
  };

  return labels[status] || status;
}

function ParentAttendancePage({ schoolId }) {
  const { selectedChild } = useParentChild();

  const [enrollments, setEnrollments] = useState([]);
  const [sessions, setSessions] = useState([]);

  const [selectedEnrollmentId, setSelectedEnrollmentId] = useState('');

  const [history, setHistory] = useState(null);
  const [loading, setLoading] = useState(true);
  const [historyLoading, setHistoryLoading] = useState(false);

  const [error, setError] = useState('');
  const [historyError, setHistoryError] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  useEffect(() => {
    let active = true;

    async function loadData() {
      try {
        setLoading(true);
        setError('');

        const [enrollmentResponse, sessionResponse] =
          await Promise.all([
            enrollmentService.getEnrollments(schoolId),
            enrollmentService.getSessions(schoolId),
          ]);

        if (!active) return;

        setEnrollments(getList(enrollmentResponse));
        setSessions(getList(sessionResponse));
      } catch (err) {
        console.error('Failed to load parent attendance data:', err);

        if (active) {
          setError(
            err.response?.data?.detail ||
            'We could not load the attendance information. Please try again.'
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    if (schoolId) {
      loadData();
    }

    return () => {
      active = false;
    };
  }, [schoolId]);

  const childEnrollments = useMemo(() => {
    if (!selectedChild) return [];

    return enrollments
      .filter(
        (enrollment) =>
          String(enrollment.student) === String(selectedChild.id)
      )
      .sort((a, b) => {
        const sessionA = sessions.find(
          (session) => String(session.id) === String(a.session_id)
        );

        const sessionB = sessions.find(
          (session) => String(session.id) === String(b.session_id)
        );

        if (sessionA?.is_current !== sessionB?.is_current) {
          return sessionA?.is_current ? -1 : 1;
        }

        return (
          new Date(b.enrollment_date) - new Date(a.enrollment_date)
        );
      });
  }, [enrollments, sessions, selectedChild]);

  const selectedEnrollment = useMemo(() => {
    return (
      childEnrollments.find(
        (item) => String(item.id) === String(selectedEnrollmentId)
      ) || childEnrollments[0] || null
    );
  }, [childEnrollments, selectedEnrollmentId]);

  useEffect(() => {
    setHistory(null);
    setHistoryError('');
    setStatusFilter('all');
  }, [selectedChild?.id]);

  useEffect(() => {
    let active = true;

    async function loadHistory() {
      if (!selectedChild || !selectedEnrollment) {
        setHistory(null);
        setHistoryLoading(false);
        return;
      }

      const session = sessions.find(
        (item) =>
          String(item.id) === String(selectedEnrollment.session_id)
      );

      if (!session) {
        setHistory(null);
        setHistoryError(
          'The academic session for this enrollment could not be found.'
        );
        return;
      }

      const today = getLocalDate();

      const endDate =
        session.end_date < today ? session.end_date : today;

      const enrollmentStart =
        selectedEnrollment.enrollment_date || session.start_date;

      const earliestAllowed =
        enrollmentStart > session.start_date
          ? enrollmentStart
          : session.start_date;

      // The history endpoint accepts a maximum of 366 calendar days.
      const latestAllowedStart = shiftDate(endDate, -365);

      const startDate =
        earliestAllowed > latestAllowedStart
          ? earliestAllowed
          : latestAllowedStart;

      if (startDate > endDate) {
        setHistory(null);
        setHistoryError(
          'Attendance records are not available yet for this enrollment.'
        );
        return;
      }

      try {
        setHistoryLoading(true);
        setHistoryError('');
        setHistory(null);

        const response = await attendanceService.getHistory(
          schoolId,
          {
            classId: selectedEnrollment.class_id,
            sessionId: selectedEnrollment.session_id,
            studentId: selectedChild.id,
            startDate,
            endDate,
          }
        );

        if (active) {
          setHistory(response);
        }
      } catch (err) {
        console.error('Failed to load attendance history:', err);

        if (active) {
          setHistoryError(
            err.response?.data?.detail ||
            'We could not load this attendance history. Please try again.'
          );
        }
      } finally {
        if (active) setHistoryLoading(false);
      }
    }

    loadHistory();

    return () => {
      active = false;
    };
  }, [
    schoolId,
    selectedChild,
    selectedEnrollment,
    sessions,
  ]);

  const visibleDays = useMemo(() => {
    if (!history?.days) return [];

    return [...history.days]
      .reverse()
      .map((day) => ({
        ...day,
        records: (day.records || []).filter((record) =>
          statusFilter === 'all'
            ? true
            : record.status === statusFilter
        ),
      }))
      .filter((day) => day.records.length > 0);
  }, [history, statusFilter]);

  if (loading) {
    return (
      <div className="parent-attendance-page">
        <div className="parent-attendance-loading">
          Loading attendance information...
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="parent-attendance-page">
        <div className="parent-attendance-message error">
          <h3>Unable to load attendance</h3>
          <p>{error}</p>
        </div>
      </div>
    );
  }

  if (!selectedChild) {
    return (
      <div className="parent-attendance-page">
        <div className="parent-attendance-message">
          <h3>No child selected</h3>
          <p>Select a child from the My Children page to view attendance.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="parent-attendance-page">
      <div className="parent-attendance-header">
        <div>
          <span className="parent-attendance-eyebrow">
            PARENT PORTAL
          </span>

          <h1>Attendance</h1>

          <p>
            Monitor {selectedChild.first_name}'s attendance records
            and daily school attendance.
          </p>
        </div>
      </div>

      <div className="parent-attendance-child-panel">
        <div className="parent-attendance-child-info">
          <div className="parent-attendance-avatar">
            {selectedChild.first_name?.charAt(0)}
            {selectedChild.last_name?.charAt(0)}
          </div>

          <div>
            <span>Selected child</span>
            <h3>{selectedChild.full_name}</h3>
            <p>
              {selectedChild.admission_number || 'No admission number'}
            </p>
          </div>
        </div>

        <div className="parent-attendance-enrollment-select">
          <label htmlFor="attendance-enrollment">
            Class / Academic session
          </label>

          <select
            id="attendance-enrollment"
            value={selectedEnrollment?.id || ''}
            onChange={(event) =>
              setSelectedEnrollmentId(event.target.value)
            }
          >
            {childEnrollments.map((enrollment) => (
              <option key={enrollment.id} value={enrollment.id}>
                {enrollment.class_name} — {enrollment.session_name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {childEnrollments.length === 0 ? (
        <div className="parent-attendance-message">
          <h3>No enrollment records found</h3>
          <p>
            There are currently no academic enrollment records
            available for {selectedChild.first_name}.
          </p>
        </div>
      ) : (
        <>
          {historyLoading ? (
            <div className="parent-attendance-loading">
              Loading attendance records...
            </div>
          ) : historyError ? (
            <div className="parent-attendance-message">
              <h3>Attendance unavailable</h3>
              <p>{historyError}</p>
            </div>
          ) : history ? (
            <>
              <div className="parent-attendance-session-info">
                <div>
                  <span>Class</span>
                  <strong>{history.class_name}</strong>
                </div>

                <div>
                  <span>Academic session</span>
                  <strong>{history.session_name}</strong>
                </div>

                <div>
                  <span>Period covered</span>
                  <strong>
                    {formatDate(history.start_date)} –{' '}
                    {formatDate(history.end_date)}
                  </strong>
                </div>
              </div>

              <div className="parent-attendance-summary">
                <div className="parent-attendance-summary-card rate-card">
                  <span>Attendance rate</span>
                  <strong>
                    {history.summary.attendance_rate === null
                      ? '—'
                      : `${history.summary.attendance_rate}%`}
                  </strong>
                  <small>Present and late days</small>
                </div>

                <div className="parent-attendance-summary-card">
                  <span>Present</span>
                  <strong>{history.summary.present}</strong>
                  <small>Days present</small>
                </div>

                <div className="parent-attendance-summary-card">
                  <span>Absent</span>
                  <strong>{history.summary.absent}</strong>
                  <small>Days absent</small>
                </div>

                <div className="parent-attendance-summary-card">
                  <span>Late</span>
                  <strong>{history.summary.late}</strong>
                  <small>Late arrivals</small>
                </div>

                <div className="parent-attendance-summary-card">
                  <span>Excused</span>
                  <strong>{history.summary.excused}</strong>
                  <small>Excused absences</small>
                </div>

                <div className="parent-attendance-summary-card">
                  <span>Not recorded</span>
                  <strong>{history.summary.unrecorded}</strong>
                  <small>Missing attendance entries</small>
                </div>
              </div>

              <div className="parent-attendance-history">
                <div className="parent-attendance-history-header">
                  <div>
                    <h2>Attendance history</h2>
                    <p>
                      Daily attendance records for{' '}
                      {selectedChild.first_name}.
                    </p>
                  </div>

                  <div className="parent-attendance-filter">
                    <label htmlFor="attendance-status-filter">
                      Filter
                    </label>

                    <select
                      id="attendance-status-filter"
                      value={statusFilter}
                      onChange={(event) =>
                        setStatusFilter(event.target.value)
                      }
                    >
                      <option value="all">All statuses</option>
                      <option value="present">Present</option>
                      <option value="absent">Absent</option>
                      <option value="late">Late</option>
                      <option value="excused">Excused</option>
                      <option value="unrecorded">Not recorded</option>
                    </select>
                  </div>
                </div>

                {visibleDays.length === 0 ? (
                  <div className="parent-attendance-empty">
                    <h3>No matching records</h3>
                    <p>
                      There are no attendance records matching
                      this filter for the selected period.
                    </p>
                  </div>
                ) : (
                  <div className="parent-attendance-record-list">
                    {visibleDays.map((day) => (
                      <div
                        className="parent-attendance-day"
                        key={day.date}
                      >
                        <div className="parent-attendance-day-date">
                          <strong>{formatDate(day.date)}</strong>
                          <span>{formatWeekday(day.date)}</span>
                        </div>

                        <div className="parent-attendance-day-records">
                          {day.records.map((record) => (
                            <div
                              className="parent-attendance-record"
                              key={record.attendance_id || `${day.date}-${record.enrollment_id}`}
                            >
                              <div className="parent-attendance-record-main">
                                <span
                                  className={`attendance-status status-${record.status}`}
                                >
                                  {getStatusLabel(record.status)}
                                </span>

                                {record.remarks && (
                                  <p>{record.remarks}</p>
                                )}
                              </div>

                              {record.marked_by && (
                                <small>
                                  Recorded by {record.marked_by}
                                </small>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <p className="parent-attendance-footnote">
                Attendance rate is calculated using present, late,
                and absent records. Excused and unrecorded days are
                excluded from the rate.
              </p>
            </>
          ) : null}
        </>
      )}
    </div>
  );
}

export default ParentAttendancePage;
