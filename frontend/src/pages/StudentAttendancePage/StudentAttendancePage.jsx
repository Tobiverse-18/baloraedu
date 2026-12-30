import { useCallback, useEffect, useState } from 'react';
import {
  CalendarDays,
  CalendarCheck,
  Clock3,
  CheckCircle2,
  XCircle,
  AlertCircle,
  RefreshCw,
  GraduationCap,
  ClipboardList,
  Filter,
} from 'lucide-react';

import schoolService from '../../services/schoolService';
import attendanceService from '../../services/attendanceService';
import './StudentAttendancePage.css';

function getTodayLocalDate() {
  const today = new Date();
  const year = today.getFullYear();
  const month = String(today.getMonth() + 1).padStart(2, '0');
  const day = String(today.getDate()).padStart(2, '0');

  return `${year}-${month}-${day}`;
}

function getErrorMessage(error) {
  const data = error.response?.data;

  if (typeof data?.detail === 'string') {
    return data.detail;
  }

  if (error.response?.status === 403) {
    return 'Your account does not have permission to access attendance records.';
  }

  if (error.response?.status === 404) {
    return 'The attendance service or requested academic record could not be found.';
  }

  return 'We could not load your attendance. Please try again.';
}

function formatDate(value) {
  if (!value) return 'Date unavailable';

  const date = new Date(`${value}T12:00:00`);

  return date.toLocaleDateString('en-NG', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

function getStatusLabel(status) {
  const labels = {
    present: 'Present',
    absent: 'Absent',
    late: 'Late',
    excused: 'Excused',
    unrecorded: 'Not recorded',
  };

  return labels[status] || 'Unknown';
}

function StudentAttendancePage({ schoolId }) {
  const [attendance, setAttendance] = useState(null);
  const [dashboard, setDashboard] = useState(null);

  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filterError, setFilterError] = useState('');

  const loadAttendance = useCallback(async (selectedStart, selectedEnd) => {
    try {
      setLoading(true);
      setError('');
      setFilterError('');

      const dashboardData = await schoolService.getStudentDashboard(schoolId);

      setDashboard(dashboardData);

      const enrollment = dashboardData?.current_enrollment;
      const session = dashboardData?.current_session;

      if (
        !enrollment?.class_id
        || !enrollment?.session_id
        || !session?.start_date
        || !session?.end_date
      ) {
        setAttendance(null);
        setStartDate('');
        setEndDate('');
        return;
      }

      const today = getTodayLocalDate();

      const defaultStart = enrollment.enrollment_date
        && enrollment.enrollment_date > session.start_date
        ? enrollment.enrollment_date
        : session.start_date;

      const defaultEnd = today < session.end_date
        ? today
        : session.end_date;

      const requestStart = selectedStart || defaultStart;
      const requestEnd = selectedEnd || defaultEnd;

      setStartDate(requestStart);
      setEndDate(requestEnd);

      if (requestStart < session.start_date || requestEnd > session.end_date) {
        setFilterError(
          'The selected dates must fall within the current academic session.'
        );
        setAttendance(null);
        return;
      }

      if (requestStart > requestEnd) {
        setFilterError('The start date cannot be after the end date.');
        setAttendance(null);
        return;
      }

      if (requestEnd > today) {
        setFilterError('You cannot view attendance for future dates.');
        setAttendance(null);
        return;
      }

      const history = await attendanceService.getHistory(schoolId, {
        classId: enrollment.class_id,
        sessionId: enrollment.session_id,
        startDate: requestStart,
        endDate: requestEnd,
      });

      setAttendance(history);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
      setAttendance(null);
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadAttendance();
  }, [loadAttendance]);

  const handleFilterSubmit = (event) => {
    event.preventDefault();

    if (!startDate || !endDate) {
      setFilterError('Please select both a start date and an end date.');
      return;
    }

    loadAttendance(startDate, endDate);
  };

  const handleRefresh = () => {
    loadAttendance(startDate || undefined, endDate || undefined);
  };

  if (loading) {
    return (
      <section className="student-attendance-state">
        <RefreshCw className="student-attendance-spin" size={24} />
        <span>Loading your attendance...</span>
      </section>
    );
  }

  if (error) {
    return (
      <section className="student-attendance-error">
        <div className="student-attendance-state-icon">
          <AlertCircle size={24} />
        </div>

        <div>
          <h3>Attendance unavailable</h3>
          <p>{error}</p>

          <button type="button" onClick={handleRefresh}>
            <RefreshCw size={16} />
            Try again
          </button>
        </div>
      </section>
    );
  }

  const enrollment = dashboard?.current_enrollment;
  const session = dashboard?.current_session;

  if (!enrollment || !session) {
    return (
      <div className="student-attendance-page">
        <div className="student-attendance-heading">
          <div>
            <span className="student-attendance-eyebrow">
              STUDENT PORTAL
            </span>
            <h2>My Attendance</h2>
            <p>Keep track of your school attendance.</p>
          </div>
        </div>

        <section className="student-attendance-empty">
          <div className="student-attendance-empty-icon">
            <GraduationCap size={32} />
          </div>

          <h3>No current enrollment found</h3>

          <p>
            Your attendance records will appear here once you have an active
            enrollment in the current academic session.
          </p>
        </section>
      </div>
    );
  }

  const summary = attendance?.summary || {};
  const days = attendance?.days || [];

  const attendanceRate = summary.attendance_rate;
  const hasAttendanceRate = attendanceRate !== null
    && attendanceRate !== undefined;

  const totalMarked = summary.total_marked || 0;

  return (
    <div className="student-attendance-page">
      <div className="student-attendance-heading">
        <div>
          <span className="student-attendance-eyebrow">
            STUDENT PORTAL
          </span>

          <h2>My Attendance</h2>

          <p>
            Monitor your attendance record and keep track of your school days.
          </p>
        </div>

        <button
          type="button"
          className="student-attendance-refresh"
          onClick={handleRefresh}
          title="Refresh attendance"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <section className="student-attendance-overview">
        <div className="student-attendance-overview-icon">
          <GraduationCap size={25} />
        </div>

        <div className="student-attendance-overview-info">
          <span>YOUR CURRENT CLASS</span>
          <h3>{enrollment.class_name}</h3>

          <div className="student-attendance-overview-meta">
            <span>
              <CalendarCheck size={15} />
              {session.name || enrollment.session_name}
            </span>

            <span>
              <ClipboardList size={15} />
              {summary.expected_student_days || 0} Expected School Days
            </span>
          </div>
        </div>

        <div className="student-attendance-rate">
          <div
            className="student-attendance-rate-circle"
            style={{
              '--attendance-rate': `${hasAttendanceRate ? attendanceRate : 0}%`,
            }}
          >
            <div>
              <strong>
                {hasAttendanceRate ? `${attendanceRate}%` : '--'}
              </strong>
              <span>Attendance</span>
            </div>
          </div>
        </div>
      </section>

      <section className="student-attendance-stats">
        <article className="student-attendance-stat">
          <div className="student-attendance-stat-icon present">
            <CheckCircle2 size={21} />
          </div>
          <div>
            <span>Present</span>
            <strong>{summary.present || 0}</strong>
          </div>
        </article>

        <article className="student-attendance-stat">
          <div className="student-attendance-stat-icon absent">
            <XCircle size={21} />
          </div>
          <div>
            <span>Absent</span>
            <strong>{summary.absent || 0}</strong>
          </div>
        </article>

        <article className="student-attendance-stat">
          <div className="student-attendance-stat-icon late">
            <Clock3 size={21} />
          </div>
          <div>
            <span>Late</span>
            <strong>{summary.late || 0}</strong>
          </div>
        </article>

        <article className="student-attendance-stat">
          <div className="student-attendance-stat-icon excused">
            <CalendarCheck size={21} />
          </div>
          <div>
            <span>Excused</span>
            <strong>{summary.excused || 0}</strong>
          </div>
        </article>

        <article className="student-attendance-stat">
          <div className="student-attendance-stat-icon unrecorded">
            <AlertCircle size={21} />
          </div>
          <div>
            <span>Not recorded</span>
            <strong>{summary.unrecorded || 0}</strong>
          </div>
        </article>
      </section>

      <section className="student-attendance-history">
        <div className="student-attendance-section-heading">
          <div>
            <h3>Attendance history</h3>
            <p>Review your attendance records by date.</p>
          </div>
        </div>

        <form
          className="student-attendance-filter"
          onSubmit={handleFilterSubmit}
        >
          <div className="student-attendance-filter-heading">
            <Filter size={17} />
            <span>Filter by date</span>
          </div>

          <label>
            <span>From</span>
            <input
              type="date"
              value={startDate}
              min={session.start_date}
              max={endDate || getTodayLocalDate()}
              onChange={(event) => setStartDate(event.target.value)}
              required
            />
          </label>

          <label>
            <span>To</span>
            <input
              type="date"
              value={endDate}
              min={startDate || session.start_date}
              max={getTodayLocalDate() < session.end_date
                ? getTodayLocalDate()
                : session.end_date}
              onChange={(event) => setEndDate(event.target.value)}
              required
            />
          </label>

          <button type="submit" disabled={loading}>
            <Filter size={15} />
            Apply filter
          </button>
        </form>

        {filterError && (
          <p className="student-attendance-filter-error">
            <AlertCircle size={15} />
            {filterError}
          </p>
        )}

        <div className="student-attendance-history-meta">
          <span>
            <CalendarDays size={15} />
            {attendance?.start_date && attendance?.end_date
              ? `${formatDate(attendance.start_date)} – ${formatDate(attendance.end_date)}`
              : 'Selected date range'}
          </span>

          <span>{totalMarked} marked school days</span>
        </div>

        {days.length === 0 ? (
          <div className="student-attendance-empty-history">
            <CalendarDays size={28} />
            <h3>No attendance history found</h3>
            <p>
              There are no instructional school days or attendance records
              available for the selected date range.
            </p>
          </div>
        ) : (
          <div className="student-attendance-records">
            {days.map((day) => {
              const record = day.records?.[0];
              const status = record?.status || 'unrecorded';

              return (
                <article
                  className="student-attendance-record"
                  key={day.date}
                >
                  <div className="student-attendance-record-date">
                    <div className="student-attendance-record-date-icon">
                      <CalendarDays size={19} />
                    </div>

                    <div>
                      <strong>{formatDate(day.date)}</strong>
                      <span>{day.weekday}</span>
                    </div>
                  </div>

                  <div className="student-attendance-record-details">
                    {record?.remarks ? (
                      <span>{record.remarks}</span>
                    ) : (
                      <span>
                        {record?.marked_by
                          ? `Marked by ${record.marked_by}`
                          : 'No additional remarks'}
                      </span>
                    )}
                  </div>

                  <span
                    className={`student-attendance-status ${status}`}
                  >
                    {getStatusLabel(status)}
                  </span>
                </article>
              );
            })}
          </div>
        )}

        <p className="student-attendance-note">
          Attendance percentage is calculated from present, absent, and late
          records. Excused and unrecorded days are excluded.
        </p>
      </section>
    </div>
  );
}

export default StudentAttendancePage;