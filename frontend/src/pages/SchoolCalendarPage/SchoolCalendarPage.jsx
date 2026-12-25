
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  Clock3,
  LoaderCircle,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from 'lucide-react';

import schoolCalendarService from '../../services/schoolCalendarService';

import './SchoolCalendarPage.css';

const EVENT_TYPES = [
  { value: 'public_holiday', label: 'Public Holiday' },
  { value: 'school_holiday', label: 'School Holiday' },
  { value: 'midterm_break', label: 'Midterm Break' },
  { value: 'vacation', label: 'School Vacation' },
  { value: 'school_closure', label: 'School Closure' },
  { value: 'exam', label: 'Examination' },
  { value: 'staff_training', label: 'Staff Training' },
  { value: 'special_school_day', label: 'Special School Day' },
  { value: 'other', label: 'Other Event' },
];

const CLOSED_TYPES = [
  'public_holiday',
  'school_holiday',
  'midterm_break',
  'vacation',
  'school_closure',
];

const REQUIRED_TYPES = ['exam', 'special_school_day'];

const EMPTY_FORM = {
  title: '',
  description: '',
  event_type: 'other',
  start_date: '',
  end_date: '',
  attendance_rule: 'required',
  is_active: true,
};

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

function formatLocalDate(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');

  return `${year}-${month}-${day}`;
}

function getToday() {
  return formatLocalDate(new Date());
}

function getArray(data) {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

function getErrorMessage(error) {
  const data = error.response?.data;

  if (typeof data?.detail === 'string') {
    return data.detail;
  }

  if (data && typeof data === 'object') {
    const messages = Object.entries(data)
      .map(([field, value]) => {
        const message = Array.isArray(value)
          ? value.join(' ')
          : typeof value === 'string'
            ? value
            : '';

        return message ? `${field}: ${message}` : '';
      })
      .filter(Boolean);

    if (messages.length) return messages.join(' ');
  }

  if (error.response?.status === 403) {
    return 'You do not have permission to perform this action.';
  }

  return 'Something went wrong. Please try again.';
}

function getMonthLabel(date) {
  return date.toLocaleDateString('en-NG', {
    month: 'long',
    year: 'numeric',
  });
}

function getEventLabel(type) {
  return EVENT_TYPES.find((item) => item.value === type)?.label || type;
}

function getEventClass(type) {
  if (CLOSED_TYPES.includes(type)) return 'calendar-event-closed';
  if (type === 'exam') return 'calendar-event-exam';
  if (type === 'staff_training') return 'calendar-event-training';
  if (type === 'special_school_day') return 'calendar-event-special';

  return 'calendar-event-other';
}

function getInitials(title) {
  return title
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0])
    .join('')
    .toUpperCase();
}

function SchoolCalendarPage() {
  const { schoolId } = useParams();
  const navigate = useNavigate();

  const [currentMonth, setCurrentMonth] = useState(() => {
    const today = new Date();
    return new Date(today.getFullYear(), today.getMonth(), 1);
  });

  const [selectedDate, setSelectedDate] = useState(getToday());
  const [events, setEvents] = useState([]);
  const [dayStatus, setDayStatus] = useState(null);

  // Effective permission state
  const [permissionLoading, setPermissionLoading] = useState(true);
  const [permissionsError, setPermissionsError] = useState('');
  const [canViewCalendar, setCanViewCalendar] = useState(false);
  const [canManageCalendar, setCanManageCalendar] = useState(false);

  const [loading, setLoading] = useState(true);
  const [statusLoading, setStatusLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editingEvent, setEditingEvent] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);

  const monthStart = formatLocalDate(currentMonth);

  const monthEnd = formatLocalDate(
    new Date(
      currentMonth.getFullYear(),
      currentMonth.getMonth() + 1,
      0
    )
  );

  // Load the authenticated user's effective school permissions.
  const loadPermissions = useCallback(async () => {
    try {
      setPermissionLoading(true);
      setPermissionsError('');

      const response = await schoolCalendarService.getMyPermissions(
        schoolId
      );

      const permissions = Array.isArray(response?.permissions)
        ? response.permissions
        : [];

      const viewPermission = permissions.find(
        (item) => item.permission === 'calendar.view'
      );

      const managePermission = permissions.find(
        (item) => item.permission === 'calendar.manage'
      );

      setCanViewCalendar(
        viewPermission?.effective_access === true
      );

      setCanManageCalendar(
        managePermission?.effective_access === true
      );
    } catch (err) {
      setCanViewCalendar(false);
      setCanManageCalendar(false);
      setPermissionsError(getErrorMessage(err));
    } finally {
      setPermissionLoading(false);
    }
  }, [schoolId]);

  const loadEvents = useCallback(async () => {
    if (!canViewCalendar) return;

    try {
      setLoading(true);
      setError('');

      const response = await schoolCalendarService.getEvents(schoolId, {
        startDate: monthStart,
        endDate: monthEnd,
      });

      setEvents(getArray(response));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [schoolId, monthStart, monthEnd, canViewCalendar]);

  const loadDayStatus = useCallback(async () => {
    if (!canViewCalendar || !selectedDate) return;

    try {
      setStatusLoading(true);

      const response = await schoolCalendarService.getDayStatus(
        schoolId,
        selectedDate
      );

      setDayStatus(response);
    } catch (err) {
      setDayStatus(null);
      setError(getErrorMessage(err));
    } finally {
      setStatusLoading(false);
    }
  }, [schoolId, selectedDate, canViewCalendar]);

  useEffect(() => {
    loadPermissions();
  }, [loadPermissions]);

  useEffect(() => {
    if (canViewCalendar) {
      loadEvents();
    }
  }, [canViewCalendar, loadEvents]);

  useEffect(() => {
    if (canViewCalendar) {
      loadDayStatus();
    }
  }, [canViewCalendar, loadDayStatus]);

  const calendarDays = useMemo(() => {
    const firstDay = new Date(
      currentMonth.getFullYear(),
      currentMonth.getMonth(),
      1
    );

    const lastDay = new Date(
      currentMonth.getFullYear(),
      currentMonth.getMonth() + 1,
      0
    );

    const mondayOffset = (firstDay.getDay() + 6) % 7;

    const days = [];

    for (let index = 0; index < mondayOffset; index += 1) {
      days.push(null);
    }

    for (let day = 1; day <= lastDay.getDate(); day += 1) {
      days.push(
        new Date(
          currentMonth.getFullYear(),
          currentMonth.getMonth(),
          day
        )
      );
    }

    while (days.length % 7 !== 0) {
      days.push(null);
    }

    return days;
  }, [currentMonth]);

  const selectedEvents = useMemo(() => {
    return events.filter(
      (event) =>
        event.start_date <= selectedDate &&
        event.end_date >= selectedDate
    );
  }, [events, selectedDate]);

  const changeMonth = (direction) => {
    setCurrentMonth(
      (previous) =>
        new Date(
          previous.getFullYear(),
          previous.getMonth() + direction,
          1
        )
    );
  };

  const selectDate = (date) => {
    if (!date) return;

    const value = formatLocalDate(date);

    setSelectedDate(value);
    setSuccess('');

    if (
      date.getMonth() !== currentMonth.getMonth() ||
      date.getFullYear() !== currentMonth.getFullYear()
    ) {
      setCurrentMonth(
        new Date(date.getFullYear(), date.getMonth(), 1)
      );
    }
  };

  const openCreateModal = () => {
    if (!canManageCalendar) return;

    setEditingEvent(null);

    setForm({
      ...EMPTY_FORM,
      start_date: selectedDate,
      end_date: selectedDate,
    });

    setError('');
    setSuccess('');
    setModalOpen(true);
  };

  const openEditModal = (event) => {
    if (!canManageCalendar) return;

    setEditingEvent(event);

    setForm({
      title: event.title || '',
      description: event.description || '',
      event_type: event.event_type,
      start_date: event.start_date,
      end_date: event.end_date,
      attendance_rule: event.attendance_rule,
      is_active: event.is_active,
    });

    setError('');
    setSuccess('');
    setModalOpen(true);
  };

  const closeModal = () => {
    if (saving) return;

    setModalOpen(false);
    setEditingEvent(null);
    setForm(EMPTY_FORM);
  };

  const handleTypeChange = (eventType) => {
    let attendanceRule = 'required';

    if (CLOSED_TYPES.includes(eventType)) {
      attendanceRule = 'closed';
    } else if (REQUIRED_TYPES.includes(eventType)) {
      attendanceRule = 'required';
    } else if (
      eventType === 'staff_training' &&
      form.attendance_rule === 'configurable'
    ) {
      attendanceRule = 'required';
    }

    setForm((previous) => ({
      ...previous,
      event_type: eventType,
      attendance_rule: attendanceRule,
    }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (!canManageCalendar) {
      setError('You do not have permission to manage calendar events.');
      return;
    }

    setError('');
    setSuccess('');

    if (!form.title.trim()) {
      setError('Please enter an event title.');
      return;
    }

    if (form.end_date < form.start_date) {
      setError('The end date cannot be earlier than the start date.');
      return;
    }

    const payload = {
      ...form,
      title: form.title.trim(),
      description: form.description.trim(),
      attendance_rule: CLOSED_TYPES.includes(form.event_type)
        ? 'closed'
        : REQUIRED_TYPES.includes(form.event_type)
          ? 'required'
          : form.attendance_rule,
    };

    try {
      setSaving(true);

      if (editingEvent) {
        await schoolCalendarService.updateEvent(
          schoolId,
          editingEvent.id,
          payload
        );

        setSuccess('Calendar event updated successfully.');
      } else {
        await schoolCalendarService.createEvent(schoolId, payload);

        setSuccess('Calendar event created successfully.');
      }

      setModalOpen(false);
      setEditingEvent(null);
      setForm(EMPTY_FORM);

      await loadEvents();
      await loadDayStatus();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (eventItem) => {
    if (!canManageCalendar) {
      setError('You do not have permission to delete calendar events.');
      return;
    }

    const confirmed = window.confirm(
      `Delete "${eventItem.title}" from the school calendar?`
    );

    if (!confirmed) return;

    try {
      setDeleting(true);
      setError('');
      setSuccess('');

      await schoolCalendarService.deleteEvent(
        schoolId,
        eventItem.id
      );

      setSuccess('Calendar event deleted successfully.');

      await loadEvents();
      await loadDayStatus();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setDeleting(false);
    }
  };

  const isToday = (date) => formatLocalDate(date) === getToday();

  const isSelected = (date) =>
    formatLocalDate(date) === selectedDate;

  const getEventsForDate = (date) => {
    const value = formatLocalDate(date);

    return events.filter(
      (event) =>
        event.start_date <= value &&
        event.end_date >= value
    );
  };

  const goToToday = () => {
    const today = new Date();

    setCurrentMonth(
      new Date(today.getFullYear(), today.getMonth(), 1)
    );

    setSelectedDate(getToday());
  };

  const statusClass = dayStatus?.can_mark_attendance
    ? 'calendar-status-open'
    : 'calendar-status-closed';

  // Wait until permissions have been verified before displaying
  // the calendar or requesting its data.
  if (permissionLoading) {
    return (
      <div className="school-calendar-page">
        <div className="calendar-loading">
          <LoaderCircle size={22} className="calendar-spinning" />
          Checking calendar permissions...
        </div>
      </div>
    );
  }

  // Fail closed if permission verification fails.
  if (permissionsError) {
    return (
      <div className="school-calendar-page">
        <div className="calendar-alert calendar-alert-error">
          <CircleAlert size={18} />
          <span>
            Unable to verify your calendar permissions: {permissionsError}
          </span>
        </div>

        <button
          type="button"
          className="calendar-refresh-button"
          onClick={loadPermissions}
        >
          <RefreshCw size={17} />
          Retry
        </button>
      </div>
    );
  }

  // Users without calendar.view cannot access the calendar.
  if (!canViewCalendar) {
    return (
      <div className="school-calendar-page">
        <div className="calendar-alert calendar-alert-error">
          <CircleAlert size={18} />
          <span>
            You do not have permission to view this school's calendar.
            Please contact your school administrator.
          </span>
        </div>

        <button
          type="button"
          className="calendar-back-button"
          onClick={() => navigate(`/schools/${schoolId}`)}
        >
          <ArrowLeft size={17} />
          School overview
        </button>
      </div>
    );
  }

  return (
    <div className="school-calendar-page">
      <div className="school-calendar-header">
        <div className="school-calendar-heading">
          <button
            type="button"
            className="calendar-back-button"
            onClick={() => navigate(`/schools/${schoolId}`)}
          >
            <ArrowLeft size={17} />
            School overview
          </button>

          <div className="calendar-heading-title">
            <div className="calendar-heading-icon">
              <CalendarDays size={25} />
            </div>

            <div>
              <span className="calendar-eyebrow">
                SCHOOL MANAGEMENT
              </span>

              <h1>School Calendar</h1>

              <p>
                Manage school events, holidays, examinations and
                instructional days.
              </p>
            </div>
          </div>
        </div>

        <div className="calendar-header-actions">
          <button
            type="button"
            className="calendar-refresh-button"
            onClick={() => {
              loadEvents();
              loadDayStatus();
            }}
            disabled={loading}
            title="Refresh calendar"
          >
            <RefreshCw
              size={17}
              className={loading ? 'calendar-spinning' : ''}
            />
          </button>

          {canManageCalendar && (
            <button
              type="button"
              className="calendar-add-button"
              onClick={openCreateModal}
            >
              <Plus size={18} />
              Add event
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="calendar-alert calendar-alert-error">
          <CircleAlert size={18} />
          <span>{error}</span>

          <button
            type="button"
            onClick={() => setError('')}
            aria-label="Dismiss error"
          >
            <X size={17} />
          </button>
        </div>
      )}

      {success && (
        <div className="calendar-alert calendar-alert-success">
          <span>{success}</span>

          <button
            type="button"
            onClick={() => setSuccess('')}
            aria-label="Dismiss message"
          >
            <X size={17} />
          </button>
        </div>
      )}

      <div className="calendar-main-grid">
        <section className="calendar-month-panel">
          <div className="calendar-month-toolbar">
            <div>
              <h2>{getMonthLabel(currentMonth)}</h2>
              <p>School events and important dates</p>
            </div>

            <div className="calendar-month-actions">
              <button
                type="button"
                onClick={goToToday}
                className="calendar-today-button"
              >
                Today
              </button>

              <button
                type="button"
                onClick={() => changeMonth(-1)}
                aria-label="Previous month"
              >
                <ChevronLeft size={19} />
              </button>

              <button
                type="button"
                onClick={() => changeMonth(1)}
                aria-label="Next month"
              >
                <ChevronRight size={19} />
              </button>
            </div>
          </div>

          <div className="calendar-grid">
            {WEEKDAYS.map((day) => (
              <div key={day} className="calendar-weekday">
                {day}
              </div>
            ))}

            {calendarDays.map((date, index) => {
              if (!date) {
                return (
                  <div
                    key={`empty-${index}`}
                    className="calendar-day calendar-day-empty"
                  />
                );
              }

              const dateEvents = getEventsForDate(date);

              return (
                <button
                  type="button"
                  key={formatLocalDate(date)}
                  className={`calendar-day ${
                    isSelected(date) ? 'calendar-day-selected' : ''
                  } ${isToday(date) ? 'calendar-day-today' : ''}`}
                  onClick={() => selectDate(date)}
                >
                  <span className="calendar-day-number">
                    {date.getDate()}
                  </span>

                  <div className="calendar-day-events">
                    {dateEvents.slice(0, 2).map((item) => (
                      <span
                        key={item.id}
                        className={`calendar-day-event ${getEventClass(
                          item.event_type
                        )}`}
                        title={item.title}
                      >
                        {item.title}
                      </span>
                    ))}

                    {dateEvents.length > 2 && (
                      <span className="calendar-more-events">
                        +{dateEvents.length - 2} more
                      </span>
                    )}
                  </div>
                </button>
              );
            })}
          </div>

          <div className="calendar-legend">
            <span>
              <i className="legend-dot legend-closed" />
              Holidays & closures
            </span>

            <span>
              <i className="legend-dot legend-exam" />
              Examinations
            </span>

            <span>
              <i className="legend-dot legend-training" />
              Staff training
            </span>

            <span>
              <i className="legend-dot legend-special" />
              Special school days
            </span>
          </div>

          {loading && (
            <div className="calendar-loading">
              <LoaderCircle size={20} className="calendar-spinning" />
              Loading calendar events...
            </div>
          )}
        </section>

        <aside className="calendar-details-panel">
          <div className="calendar-selected-date">
            <span>SELECTED DATE</span>

            <h2>
              {new Date(`${selectedDate}T12:00:00`).toLocaleDateString(
                'en-NG',
                {
                  weekday: 'long',
                  day: 'numeric',
                  month: 'long',
                }
              )}
            </h2>

            <p>{selectedDate}</p>
          </div>

          <div className="calendar-day-status">
            <div className="calendar-section-title">
              <Clock3 size={17} />
              <h3>Attendance status</h3>
            </div>

            {statusLoading ? (
              <div className="calendar-status-loading">
                <LoaderCircle size={19} className="calendar-spinning" />
                Checking date...
              </div>
            ) : dayStatus ? (
              <div className={`calendar-status-card ${statusClass}`}>
                <strong>
                  {dayStatus.can_mark_attendance
                    ? 'Instructional day'
                    : 'Attendance unavailable'}
                </strong>

                <p>{dayStatus.reason}</p>

                {dayStatus.event && (
                  <span>{dayStatus.event.title}</span>
                )}
              </div>
            ) : (
              <p className="calendar-muted">
                Unable to retrieve attendance status.
              </p>
            )}
          </div>

          <div className="calendar-selected-events">
            <div className="calendar-section-title">
              <CalendarDays size={17} />
              <h3>Events on this date</h3>
              <span>{selectedEvents.length}</span>
            </div>

            {selectedEvents.length === 0 ? (
              <div className="calendar-no-events">
                <CalendarDays size={26} />
                <strong>No scheduled events</strong>
                <p>There are no calendar events for this date.</p>
              </div>
            ) : (
              <div className="calendar-event-list">
                {selectedEvents.map((eventItem) => (
                  <article
                    key={eventItem.id}
                    className="calendar-event-card"
                  >
                    <div
                      className={`calendar-event-avatar ${getEventClass(
                        eventItem.event_type
                      )}`}
                    >
                      {getInitials(eventItem.title)}
                    </div>

                    <div className="calendar-event-information">
                      <strong>{eventItem.title}</strong>

                      <span>
                        {getEventLabel(eventItem.event_type)}
                      </span>

                      <small>
                        {eventItem.start_date === eventItem.end_date
                          ? eventItem.start_date
                          : `${eventItem.start_date} — ${eventItem.end_date}`}
                      </small>
                    </div>

                    {canManageCalendar && (
                      <div className="calendar-event-actions">
                        <button
                          type="button"
                          onClick={() => openEditModal(eventItem)}
                          title="Edit event"
                          aria-label={`Edit ${eventItem.title}`}
                        >
                          <Pencil size={15} />
                        </button>

                        <button
                          type="button"
                          onClick={() => handleDelete(eventItem)}
                          disabled={deleting}
                          title="Delete event"
                          aria-label={`Delete ${eventItem.title}`}
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}
          </div>

          {canManageCalendar && (
            <button
              type="button"
              className="calendar-add-date-event"
              onClick={openCreateModal}
            >
              <Plus size={17} />
              Add event to this date
            </button>
          )}
        </aside>
      </div>

      <section className="calendar-information-panel">
        <div>
          <h3>How attendance days work</h3>

          <p>
            Monday to Friday are normal instructional days. Weekends
            are closed by default. Holidays, breaks and school closures
            block attendance, while examinations and approved special
            school days require attendance.
          </p>
        </div>
      </section>

      {canManageCalendar && modalOpen && (
        <div
          className="calendar-modal-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) closeModal();
          }}
        >
          <div
            className="calendar-event-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="calendar-modal-title"
          >
            <div className="calendar-modal-header">
              <div>
                <span>CALENDAR MANAGEMENT</span>

                <h2 id="calendar-modal-title">
                  {editingEvent
                    ? 'Edit calendar event'
                    : 'Create calendar event'}
                </h2>
              </div>

              <button
                type="button"
                onClick={closeModal}
                disabled={saving}
                aria-label="Close modal"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleSubmit}>
              <div className="calendar-form-field">
                <label htmlFor="calendar-event-title">
                  Event title
                </label>

                <input
                  id="calendar-event-title"
                  type="text"
                  maxLength={150}
                  placeholder="e.g. Christmas Holiday"
                  value={form.title}
                  onChange={(event) =>
                    setForm((previous) => ({
                      ...previous,
                      title: event.target.value,
                    }))
                  }
                  required
                />
              </div>

              <div className="calendar-form-field">
                <label htmlFor="calendar-event-description">
                  Description
                </label>

                <textarea
                  id="calendar-event-description"
                  rows={3}
                  placeholder="Add more information about this event..."
                  value={form.description}
                  onChange={(event) =>
                    setForm((previous) => ({
                      ...previous,
                      description: event.target.value,
                    }))
                  }
                />
              </div>

              <div className="calendar-form-field">
                <label htmlFor="calendar-event-type">
                  Event category
                </label>

                <select
                  id="calendar-event-type"
                  value={form.event_type}
                  onChange={(event) =>
                    handleTypeChange(event.target.value)
                  }
                >
                  {EVENT_TYPES.map((type) => (
                    <option key={type.value} value={type.value}>
                      {type.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="calendar-form-row">
                <div className="calendar-form-field">
                  <label htmlFor="calendar-start-date">
                    Start date
                  </label>

                  <input
                    id="calendar-start-date"
                    type="date"
                    value={form.start_date}
                    onChange={(event) =>
                      setForm((previous) => ({
                        ...previous,
                        start_date: event.target.value,
                      }))
                    }
                    required
                  />
                </div>

                <div className="calendar-form-field">
                  <label htmlFor="calendar-end-date">
                    End date
                  </label>

                  <input
                    id="calendar-end-date"
                    type="date"
                    min={form.start_date || undefined}
                    value={form.end_date}
                    onChange={(event) =>
                      setForm((previous) => ({
                        ...previous,
                        end_date: event.target.value,
                      }))
                    }
                    required
                  />
                </div>
              </div>

              <div className="calendar-form-field">
                <label htmlFor="calendar-attendance-rule">
                  Attendance expectation
                </label>

                <select
                  id="calendar-attendance-rule"
                  value={form.attendance_rule}
                  disabled={
                    CLOSED_TYPES.includes(form.event_type) ||
                    REQUIRED_TYPES.includes(form.event_type)
                  }
                  onChange={(event) =>
                    setForm((previous) => ({
                      ...previous,
                      attendance_rule: event.target.value,
                    }))
                  }
                >
                  <option value="required">
                    Attendance Required
                  </option>

                  <option value="closed">
                    Attendance Not Required
                  </option>
                </select>

                <small>
                  {CLOSED_TYPES.includes(form.event_type)
                    ? 'This event automatically blocks attendance.'
                    : REQUIRED_TYPES.includes(form.event_type)
                      ? 'Attendance is mandatory for this event.'
                      : 'Choose whether students are expected to attend.'}
                </small>
              </div>

              {editingEvent && (
                <label className="calendar-active-toggle">
                  <input
                    type="checkbox"
                    checked={form.is_active}
                    onChange={(event) =>
                      setForm((previous) => ({
                        ...previous,
                        is_active: event.target.checked,
                      }))
                    }
                  />

                  <span>Active calendar event</span>
                </label>
              )}

              <div className="calendar-modal-actions">
                <button
                  type="button"
                  className="calendar-cancel-button"
                  onClick={closeModal}
                  disabled={saving}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="calendar-submit-button"
                  disabled={saving}
                >
                  {saving ? (
                    <>
                      <LoaderCircle
                        size={17}
                        className="calendar-spinning"
                      />
                      Saving...
                    </>
                  ) : (
                    <>
                      <Plus size={17} />
                      {editingEvent
                        ? 'Save changes'
                        : 'Create event'}
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default SchoolCalendarPage;
