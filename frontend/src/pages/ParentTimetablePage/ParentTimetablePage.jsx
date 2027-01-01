
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CalendarDays,
  Clock3,
  MapPin,
  UserRound,
  BookOpen,
  RefreshCw,
  CalendarClock,
} from 'lucide-react';

import { useParentChild } from '../../context/ParentChildContext';
import timetableService from '../../services/timetableService';
import enrollmentService from '../../services/enrollmentService';
import academicService from '../../services/academicService';

import './ParentTimetablePage.css';

const WEEKDAYS = [
  { value: 1, label: 'Monday', short: 'MON' },
  { value: 2, label: 'Tuesday', short: 'TUE' },
  { value: 3, label: 'Wednesday', short: 'WED' },
  { value: 4, label: 'Thursday', short: 'THU' },
  { value: 5, label: 'Friday', short: 'FRI' },
];

const getList = (data) => {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  return [];
};

const getId = (value) => {
  if (value && typeof value === 'object') {
    return value.id;
  }

  return value;
};

const formatTime = (value) => {
  if (!value) return '';

  const [hours, minutes] = value.split(':');
  const date = new Date();

  date.setHours(Number(hours), Number(minutes), 0, 0);

  return date.toLocaleTimeString([], {
    hour: 'numeric',
    minute: '2-digit',
  });
};

const formatTimeRange = (period) => {
  if (!period) return 'Time unavailable';

  const start = formatTime(period.start_time);
  const end = formatTime(period.end_time);

  if (!start || !end) return 'Time unavailable';

  return `${start} – ${end}`;
};

function ParentTimetablePage({ schoolId }) {
  const { selectedChild, loading: childLoading } = useParentChild();

  const [timetable, setTimetable] = useState(null);
  const [periods, setPeriods] = useState([]);
  const [currentSession, setCurrentSession] = useState(null);
  const [currentTerm, setCurrentTerm] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadTimetable = useCallback(async () => {
    if (!schoolId || !selectedChild?.id) {
      setTimetable(null);
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      setError('');

      const [
        enrollmentResponse,
        sessionResponse,
        termResponse,
        timetableResponse,
        periodResponse,
      ] = await Promise.all([
        enrollmentService.getEnrollments(schoolId),
        enrollmentService.getSessions(schoolId),
        academicService.getTerms(schoolId),
        timetableService.getTimetables(schoolId),
        timetableService.getPeriods(schoolId),
      ]);

      const enrollments = getList(enrollmentResponse);
      const sessions = getList(sessionResponse);

      // academicService methods return Axios responses.
      const terms = getList(termResponse?.data ?? termResponse);
      const timetables = getList(timetableResponse);
      const schoolPeriods = getList(periodResponse);

      setPeriods(schoolPeriods);

      const session = sessions.find(
        (item) => item.is_current === true
      );

      if (!session) {
        setCurrentSession(null);
        setCurrentTerm(null);
        setTimetable(null);
        return;
      }

      setCurrentSession(session);

      const term = terms.find(
        (item) =>
          item.is_current === true &&
          String(getId(item.session)) === String(session.id)
      );

      if (!term) {
        setCurrentTerm(null);
        setTimetable(null);
        return;
      }

      setCurrentTerm(term);

      // Only use the selected child's active enrollment
      // in the current academic session.
      const enrollment = enrollments.find(
        (item) =>
          String(getId(item.student)) === String(selectedChild.id) &&
          String(getId(item.session_id ?? item.session)) ===
            String(session.id) &&
          item.status === 'active'
      );

      if (!enrollment) {
        setTimetable(null);
        return;
      }

      // Parents can only see published timetables.
      const publishedTimetable = timetables.find(
        (item) =>
          item.status === 'published' &&
          String(getId(item.school_class)) ===
            String(getId(enrollment.class_id)) &&
          String(getId(item.term)) === String(term.id)
      );

      setTimetable(publishedTimetable || null);
    } catch (err) {
      console.error('Failed to load parent timetable:', err);

      setError(
        err.response?.data?.detail ||
          'Unable to load the timetable. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  }, [schoolId, selectedChild?.id]);

  useEffect(() => {
    if (!childLoading) {
      loadTimetable();
    }
  }, [childLoading, loadTimetable]);

  const periodMap = useMemo(() => {
    return new Map(
      periods.map((period) => [String(period.id), period])
    );
  }, [periods]);

  const weeklySchedule = useMemo(() => {
    const entries = timetable?.entries || [];

    return WEEKDAYS.map((day) => {
      const dayEntries = entries
        .filter((entry) => Number(entry.weekday) === day.value)
        .map((entry) => ({
          ...entry,
          periodDetails: periodMap.get(String(getId(entry.period))),
        }))
        .sort((a, b) => {
          const periodA = a.periodDetails;
          const periodB = b.periodDetails;

          if (periodA && periodB) {
            return (
              Number(periodA.order) - Number(periodB.order)
            );
          }

          return String(periodA?.start_time || '').localeCompare(
            String(periodB?.start_time || '')
          );
        });

      return {
        ...day,
        entries: dayEntries,
      };
    });
  }, [timetable, periodMap]);

  const today = new Date().getDay();
  const todayWeekday = today === 0 ? 7 : today;

  if (childLoading || loading) {
    return (
      <div className="parent-timetable-loading">
        <div className="parent-timetable-spinner" />
        <p>Loading current timetable...</p>
      </div>
    );
  }

  return (
    <div className="parent-timetable-page">
      <div className="parent-timetable-header">
        <div>
          <span className="parent-timetable-eyebrow">
            PARENT PORTAL
          </span>

          <h1>Timetable</h1>

          <p>
            View your child's current weekly class schedule.
          </p>
        </div>

        <button
          type="button"
          className="parent-timetable-refresh"
          onClick={loadTimetable}
          disabled={loading}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {selectedChild && (
        <div className="parent-timetable-child-card">
          <div className="parent-timetable-child-icon">
            <UserRound size={22} />
          </div>

          <div className="parent-timetable-child-info">
            <span>SELECTED CHILD</span>
            <h3>
              {selectedChild.full_name ||
                selectedChild.student_name ||
                selectedChild.name ||
                'Student'}
            </h3>
          </div>

          <div className="parent-timetable-session">
            <CalendarDays size={17} />

            <div>
              <span>Academic session</span>
              <strong>
                {currentSession?.name || 'Not available'}
              </strong>
            </div>
          </div>

          <div className="parent-timetable-session">
            <CalendarClock size={17} />

            <div>
              <span>Current term</span>
              <strong>
                {currentTerm?.name || 'Not available'}
              </strong>
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="parent-timetable-error">
          <p>{error}</p>

          <button type="button" onClick={loadTimetable}>
            Try again
          </button>
        </div>
      )}

      {!error && !currentSession && (
        <div className="parent-timetable-empty">
          <CalendarDays size={36} />

          <h3>No current academic session</h3>

          <p>
            The school has not set a current academic session yet.
          </p>
        </div>
      )}

      {!error && currentSession && !currentTerm && (
        <div className="parent-timetable-empty">
          <CalendarClock size={36} />

          <h3>No current term</h3>

          <p>
            The school has not set a current academic term yet.
          </p>
        </div>
      )}

      {!error && currentTerm && !timetable && (
        <div className="parent-timetable-empty">
          <BookOpen size={36} />

          <h3>Timetable not available yet</h3>

          <p>
            There is no published timetable for {selectedChild?.full_name ||
              selectedChild?.student_name ||
              'this child'} in the current term.
          </p>
        </div>
      )}

      {!error && timetable && (
        <>
          <div className="parent-timetable-section-heading">
            <div>
              <h2>Weekly class schedule</h2>
              <p>
                {timetable.class_name || 'Current class'} ·{' '}
                {timetable.term_name || currentTerm?.name}
              </p>
            </div>

            <span className="parent-timetable-published">
              Published
            </span>
          </div>

          <div className="parent-timetable-week">
            {weeklySchedule.map((day) => (
              <section
                className={`parent-timetable-day ${
                  todayWeekday === day.value
                    ? 'is-today'
                    : ''
                }`}
                key={day.value}
              >
                <div className="parent-timetable-day-heading">
                  <div className="parent-timetable-day-label">
                    <span>{day.short}</span>
                    <h3>{day.label}</h3>
                  </div>

                  {todayWeekday === day.value && (
                    <span className="parent-timetable-today">
                      Today
                    </span>
                  )}
                </div>

                {day.entries.length === 0 ? (
                  <div className="parent-timetable-no-lessons">
                    No classes scheduled
                  </div>
                ) : (
                  <div className="parent-timetable-lessons">
                    {day.entries.map((entry) => (
                      <article
                        className="parent-timetable-lesson"
                        key={entry.id}
                      >
                        <div className="parent-timetable-lesson-time">
                          <Clock3 size={15} />
                          <span>
                            {formatTimeRange(entry.periodDetails)}
                          </span>
                        </div>

                        <div className="parent-timetable-lesson-main">
                          <h4>
                            {entry.subject_name || 'Subject'}
                          </h4>

                          <div className="parent-timetable-lesson-details">
                            {entry.teacher_name && (
                              <span>
                                <UserRound size={14} />
                                {entry.teacher_name}
                              </span>
                            )}

                            {entry.classroom_name && (
                              <span>
                                <MapPin size={14} />
                                {entry.classroom_name}
                              </span>
                            )}
                          </div>
                        </div>

                        <span className="parent-timetable-period">
                          {entry.period_name || 'Period'}
                        </span>
                      </article>
                    ))}
                  </div>
                )}
              </section>
            ))}
          </div>

          <div className="parent-timetable-footer">
            <Clock3 size={15} />
            <span>
              Lesson times are based on the school's published
              timetable periods.
            </span>
          </div>
        </>
      )}
    </div>
  );
}

export default ParentTimetablePage;
