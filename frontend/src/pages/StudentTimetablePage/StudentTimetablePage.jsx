
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CalendarDays,
  Clock3,
  MapPin,
  BookOpen,
  RefreshCw,
  AlertCircle,
  CalendarCheck,
  GraduationCap,
} from 'lucide-react';

import timetableService from '../../services/timetableService';
import './StudentTimetablePage.css';

const weekdays = [
  { value: 1, label: 'Monday' },
  { value: 2, label: 'Tuesday' },
  { value: 3, label: 'Wednesday' },
  { value: 4, label: 'Thursday' },
  { value: 5, label: 'Friday' },
  { value: 6, label: 'Saturday' },
  { value: 7, label: 'Sunday' },
];

function formatTime(value) {
  if (!value) return 'Time unavailable';

  const [hours, minutes] = value.split(':');
  const date = new Date();

  date.setHours(Number(hours), Number(minutes), 0, 0);

  return date.toLocaleTimeString('en-NG', {
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  });
}

function getErrorMessage(error) {
  const data = error.response?.data;

  if (typeof data?.detail === 'string') {
    return data.detail;
  }

  if (error.response?.status === 403) {
    return 'Your account does not have permission to access this timetable.';
  }

  if (error.response?.status === 404) {
    return 'The timetable service could not be found.';
  }

  return 'We could not load your timetable. Please try again.';
}

function StudentTimetablePage({ schoolId }) {
  const [timetable, setTimetable] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadTimetable = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const data = await timetableService.getStudentTimetable(schoolId);

      setTimetable(data?.timetable || null);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
      setTimetable(null);
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadTimetable();
  }, [loadTimetable]);

  const groupedEntries = useMemo(() => {
    const groups = {};

    weekdays.forEach((day) => {
      groups[day.value] = [];
    });

    timetable?.entries?.forEach((entry) => {
      if (groups[entry.weekday]) {
        groups[entry.weekday].push(entry);
      }
    });

    return groups;
  }, [timetable]);

  if (loading) {
    return (
      <section className="student-timetable-state">
        <RefreshCw className="student-timetable-spin" size={24} />
        <span>Loading your timetable...</span>
      </section>
    );
  }

  if (error) {
    return (
      <section className="student-timetable-error">
        <div className="student-timetable-state-icon">
          <AlertCircle size={24} />
        </div>

        <div>
          <h3>Timetable unavailable</h3>
          <p>{error}</p>

          <button type="button" onClick={loadTimetable}>
            <RefreshCw size={16} />
            Try again
          </button>
        </div>
      </section>
    );
  }

  if (!timetable) {
    return (
      <div className="student-timetable-page">
        <div className="student-timetable-heading">
          <div>
            <span className="student-timetable-eyebrow">
              STUDENT PORTAL
            </span>
            <h2>My Timetable</h2>
            <p>View your weekly class schedule.</p>
          </div>
        </div>

        <section className="student-timetable-empty">
          <div className="student-timetable-empty-icon">
            <CalendarDays size={32} />
          </div>

          <h3>No timetable available yet</h3>

          <p>
            Your school has not published a timetable for your current class
            and academic term. Please check again later.
          </p>

          <button type="button" onClick={loadTimetable}>
            <RefreshCw size={16} />
            Refresh timetable
          </button>
        </section>
      </div>
    );
  }

  const totalLessons = timetable.entries?.length || 0;

  return (
    <div className="student-timetable-page">
      <div className="student-timetable-heading">
        <div>
          <span className="student-timetable-eyebrow">
            STUDENT PORTAL
          </span>

          <h2>My Timetable</h2>

          <p>
            Your weekly class schedule. Stay organised and keep track of your lessons.
          </p>
        </div>

        <button
          type="button"
          className="student-timetable-refresh"
          onClick={loadTimetable}
          title="Refresh timetable"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <section className="student-timetable-summary">
        <div className="student-timetable-summary-icon">
          <GraduationCap size={25} />
        </div>

        <div className="student-timetable-summary-info">
          <span>YOUR CURRENT CLASS</span>
          <h3>{timetable.class_name}</h3>

          <div className="student-timetable-summary-meta">
            <span>
              <CalendarCheck size={15} />
              {timetable.session_name}
            </span>

            <span>
              <BookOpen size={15} />
              {timetable.term_name}
            </span>
          </div>
        </div>

        <div className="student-timetable-lesson-count">
          <strong>{totalLessons}</strong>
          <span>{totalLessons === 1 ? 'Lesson' : 'Lessons'}</span>
        </div>
      </section>

      {totalLessons === 0 ? (
        <section className="student-timetable-empty student-timetable-empty-small">
          <CalendarDays size={28} />
          <h3>No lessons scheduled</h3>
          <p>
            Your published timetable does not contain any lessons yet.
          </p>
        </section>
      ) : (
        <section className="student-timetable-week">
          <div className="student-timetable-section-heading">
            <div>
              <h3>Weekly schedule</h3>
              <p>Your lessons arranged by day</p>
            </div>

            <span className="student-timetable-published">
              <span />
              Published timetable
            </span>
          </div>

          <div className="student-timetable-days">
            {weekdays.map((day) => {
              const entries = groupedEntries[day.value];

              if (!entries.length) return null;

              return (
                <article
                  className="student-timetable-day"
                  key={day.value}
                >
                  <div className="student-timetable-day-heading">
                    <div className="student-timetable-day-icon">
                      <CalendarDays size={19} />
                    </div>

                    <div>
                      <h4>{day.label}</h4>
                      <span>
                        {entries.length} {entries.length === 1 ? 'lesson' : 'lessons'}
                      </span>
                    </div>
                  </div>

                  <div className="student-timetable-lessons">
                    {entries.map((entry, index) => (
                      <div
                        className="student-timetable-lesson"
                        key={entry.id}
                      >
                        <div className="student-timetable-lesson-number">
                          {String(index + 1).padStart(2, '0')}
                        </div>

                        <div className="student-timetable-lesson-content">
                          <h5>{entry.subject_name}</h5>

                          <div className="student-timetable-lesson-details">
                            <span>
                              <Clock3 size={14} />
                              {formatTime(entry.period_start_time)}
                              {' – '}
                              {formatTime(entry.period_end_time)}
                            </span>

                            {entry.classroom_name && (
                              <span>
                                <MapPin size={14} />
                                {entry.classroom_name}
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}

export default StudentTimetablePage;
