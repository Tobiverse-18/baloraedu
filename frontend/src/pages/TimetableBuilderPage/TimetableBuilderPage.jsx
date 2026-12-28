
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CalendarDays,
  Clock3,
  Plus,
  RefreshCw,
  Pencil,
  Trash2,
  X,
  AlertCircle,
  CheckCircle2,
  Send,
  RotateCcw,
  BookOpen,
  MapPin,
  LockKeyhole,
} from 'lucide-react';

import academicService from '../../services/academicService';
import timetableService from '../../services/timetableService';
import schoolCalendarService from '../../services/schoolCalendarService';

import './TimetableBuilderPage.css';

const weekdays = [
  { value: 1, label: 'Monday', short: 'Mon' },
  { value: 2, label: 'Tuesday', short: 'Tue' },
  { value: 3, label: 'Wednesday', short: 'Wed' },
  { value: 4, label: 'Thursday', short: 'Thu' },
  { value: 5, label: 'Friday', short: 'Fri' },
];

const emptyEntryForm = {
  weekday: '1',
  period: '',
  subject_name: '',
  classroom: '',
};

function getArray(response) {
  const payload = response?.data ?? response;

  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.results)) return payload.results;
  if (Array.isArray(payload?.data)) return payload.data;

  return [];
}

function getErrorMessage(error) {
  const data = error?.response?.data;

  if (typeof data?.detail === 'string') return data.detail;
  if (typeof data?.message === 'string') return data.message;

  if (data && typeof data === 'object') {
    const messages = Object.entries(data).flatMap(([field, value]) => {
      const items = Array.isArray(value) ? value : [value];

      return items
        .filter((item) => typeof item === 'string')
        .map((item) => `${field}: ${item}`);
    });

    if (messages.length) return messages[0];
  }

  if (error?.response?.status === 403) {
    return 'You do not have permission to manage this timetable.';
  }

  if (error?.response?.status === 404) {
    return 'The requested timetable or record could not be found.';
  }

  return 'Something went wrong. Please try again.';
}

function formatTime(value) {
  if (!value) return '';

  const [hours, minutes] = value.split(':');
  const hour = Number(hours);

  if (Number.isNaN(hour)) return value;

  const suffix = hour >= 12 ? 'PM' : 'AM';

  return `${hour % 12 || 12}:${minutes} ${suffix}`;
}

function getPeriodTypeLabel(type) {
  const labels = {
    lesson: 'Lesson',
    break: 'Break',
    assembly: 'Assembly',
    other: 'Other',
  };

  return labels[String(type || '').toLowerCase()] || 'Period';
}

function getRecordName(record) {
  return (
    record?.full_name ||
    record?.name ||
    record?.title ||
    record?.class_name ||
    'Unnamed'
  );
}

function getTermSessionId(term) {
  const session = term?.session;

  if (session && typeof session === 'object') {
    return session.id || '';
  }

  return (
    session ||
    term?.session_id ||
    term?.academic_session ||
    term?.academic_session_id ||
    ''
  );
}

function StatusBadge({ status }) {
  const published = status === 'published';

  return (
    <span
      className={`builder-status ${
        published ? 'builder-status-published' : 'builder-status-draft'
      }`}
    >
      <span />
      {published ? 'Published' : 'Draft'}
    </span>
  );
}

function EntryModal({
  editingEntry,
  form,
  setForm,
  periods,
  classrooms,
  saving,
  error,
  onClose,
  onSubmit,
  onDelete,
}) {
  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  return (
    <div
      className="builder-modal-overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="builder-modal">
        <div className="builder-modal-header">
          <div>
            <span>WEEKLY TIMETABLE</span>
            <h2>{editingEntry ? 'Edit lesson' : 'Add lesson'}</h2>
            <p>
              Enter the subject and choose the day, period and optional
              classroom.
            </p>
          </div>

          <button
            type="button"
            className="builder-icon-button"
            onClick={onClose}
            aria-label="Close modal"
          >
            <X size={19} />
          </button>
        </div>

        {error && (
          <div className="builder-form-error">
            <AlertCircle size={17} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={onSubmit}>
          <div className="builder-form-grid">
            <label>
              Day *
              <select
                name="weekday"
                value={form.weekday}
                onChange={handleChange}
                required
              >
                {weekdays.map((day) => (
                  <option key={day.value} value={day.value}>
                    {day.label}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Lesson period *
              <select
                name="period"
                value={form.period}
                onChange={handleChange}
                required
              >
                <option value="">Select period</option>
                {periods.map((period) => (
                  <option key={period.id} value={period.id}>
                    {period.name} ({formatTime(period.start_time)} -{' '}
                    {formatTime(period.end_time)})
                  </option>
                ))}
              </select>
            </label>

            <label className="builder-form-full">
              Subject name *
              <input
                type="text"
                name="subject_name"
                value={form.subject_name}
                onChange={handleChange}
                placeholder="e.g. Mathematics, English Language"
                maxLength={150}
                required
              />
            </label>

            <label className="builder-form-full">
              Classroom <span className="builder-optional-label">(Optional)</span>
              <select
                name="classroom"
                value={form.classroom}
                onChange={handleChange}
              >
                <option value="">No classroom assigned</option>
                {classrooms.map((classroom) => (
                  <option key={classroom.id} value={classroom.id}>
                    {classroom.name}
                    {classroom.location ? ` — ${classroom.location}` : ''}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="builder-modal-actions">
            {editingEntry && (
              <button
                type="button"
                className="builder-delete-button"
                onClick={onDelete}
                disabled={saving}
              >
                <Trash2 size={15} />
                Delete lesson
              </button>
            )}

            <div className="builder-modal-actions-right">
              <button
                type="button"
                className="builder-cancel-button"
                onClick={onClose}
                disabled={saving}
              >
                Cancel
              </button>

              <button
                type="submit"
                className="builder-primary-button"
                disabled={saving || !form.subject_name.trim()}
              >
                {saving
                  ? 'Saving...'
                  : editingEntry
                    ? 'Save changes'
                    : 'Add lesson'}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}

function TimetableBuilderPage() {
  const { schoolId } = useParams();
  const navigate = useNavigate();

  const [sessions, setSessions] = useState([]);
  const [terms, setTerms] = useState([]);
  const [classes, setClasses] = useState([]);
  const [periods, setPeriods] = useState([]);
  const [classrooms, setClassrooms] = useState([]);
  const [timetables, setTimetables] = useState([]);

  const [selectedSession, setSelectedSession] = useState('');
  const [selectedTerm, setSelectedTerm] = useState('');
  const [selectedClass, setSelectedClass] = useState('');

  const [currentTimetable, setCurrentTimetable] = useState(null);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [loadingTerms, setLoadingTerms] = useState(false);
  const [saving, setSaving] = useState(false);
  const [permissionChecked, setPermissionChecked] = useState(false);
  const [canView, setCanView] = useState(false);
  const [canManage, setCanManage] = useState(false);

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [showEntryModal, setShowEntryModal] = useState(false);
  const [editingEntry, setEditingEntry] = useState(null);
  const [entryForm, setEntryForm] = useState(emptyEntryForm);
  const [entryError, setEntryError] = useState('');

  // Load every active period, including breaks, assembly and other periods.
  const loadPeriods = useCallback(async () => {
    const response = await timetableService.getPeriods(schoolId);
    const periodData = getArray(response);

    const activePeriods = periodData
      .filter((period) => period.is_active === true)
      .sort((a, b) => Number(a.order) - Number(b.order));

    setPeriods(activePeriods);

    return activePeriods;
  }, [schoolId]);

  // Only lesson periods can be selected when adding or editing a lesson.
  const lessonPeriods = useMemo(
    () =>
      periods.filter(
        (period) =>
          String(period.period_type).toLowerCase() === 'lesson'
      ),
    [periods]
  );

  const loadInitialData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const permissionResponse =
        await schoolCalendarService.getMyPermissions(schoolId);

      const permissions = getArray(permissionResponse?.permissions);

      const viewPermission = permissions.find(
        (permission) => permission.permission === 'timetables.view'
      );

      const managePermission = permissions.find(
        (permission) => permission.permission === 'timetables.manage'
      );

      const allowedToView = viewPermission?.effective_access === true;
      const allowedToManage = managePermission?.effective_access === true;

      setCanView(allowedToView);
      setCanManage(allowedToManage);
      setPermissionChecked(true);

      if (!allowedToView) return;

      const [
        sessionResponse,
        classResponse,
        timetableResponse,
        classroomResponse,
      ] = await Promise.all([
        academicService.getSessions(schoolId),
        academicService.getClasses(schoolId),
        timetableService.getTimetables(schoolId),
        allowedToManage
          ? timetableService.getClassrooms(schoolId)
          : Promise.resolve([]),
        loadPeriods(),
      ]);

      const sessionData = getArray(sessionResponse);
      const classData = getArray(classResponse);

      setSessions(sessionData);
      setClasses(classData);

      setClassrooms(
        getArray(classroomResponse).filter(
          (classroom) => classroom.is_active === true
        )
      );

      setTimetables(getArray(timetableResponse));

      setSelectedSession((previous) => {
        if (previous && sessionData.some((item) => item.id === previous)) {
          return previous;
        }

        const activeSession = sessionData.find(
          (item) => item.is_active || item.status === 'active'
        );

        return activeSession?.id || sessionData[0]?.id || '';
      });

      setSelectedClass((previous) => {
        if (previous && classData.some((item) => item.id === previous)) {
          return previous;
        }

        return classData[0]?.id || '';
      });
    } catch (err) {
      setError(getErrorMessage(err));
      setPermissionChecked(true);
    } finally {
      setLoading(false);
    }
  }, [schoolId, loadPeriods]);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  useEffect(() => {
    let cancelled = false;

    const loadTerms = async () => {
      if (!selectedSession || !canView) {
        setTerms([]);
        setSelectedTerm('');
        return;
      }

      try {
        setLoadingTerms(true);

        const response = await academicService.getTerms(schoolId);

        const sessionTerms = getArray(response).filter(
          (term) =>
            String(getTermSessionId(term)) === String(selectedSession)
        );

        if (cancelled) return;

        setTerms(sessionTerms);

        setSelectedTerm((previous) => {
          if (previous && sessionTerms.some((term) => term.id === previous)) {
            return previous;
          }

          return sessionTerms[0]?.id || '';
        });
      } catch (err) {
        if (!cancelled) {
          setTerms([]);
          setSelectedTerm('');
          setError(getErrorMessage(err));
        }
      } finally {
        if (!cancelled) setLoadingTerms(false);
      }
    };

    loadTerms();

    return () => {
      cancelled = true;
    };
  }, [schoolId, selectedSession, canView]);

  useEffect(() => {
    let cancelled = false;

    const loadSelectedTimetable = async () => {
      setCurrentTimetable(null);

      if (!selectedTerm || !selectedClass) return;

      const existing = timetables.find(
        (item) =>
          String(item.term) === String(selectedTerm) &&
          String(item.school_class) === String(selectedClass)
      );

      if (!existing) return;

      try {
        const response = await timetableService.getTimetable(
          schoolId,
          existing.id
        );

        if (!cancelled) setCurrentTimetable(response);
      } catch (err) {
        if (!cancelled) setError(getErrorMessage(err));
      }
    };

    loadSelectedTimetable();

    return () => {
      cancelled = true;
    };
  }, [schoolId, selectedTerm, selectedClass, timetables]);

  const selectedClassRecord = useMemo(
    () => classes.find((item) => String(item.id) === String(selectedClass)),
    [classes, selectedClass]
  );

  const selectedTermRecord = useMemo(
    () => terms.find((item) => String(item.id) === String(selectedTerm)),
    [terms, selectedTerm]
  );

  const entries = currentTimetable?.entries || [];

  const entriesBySlot = useMemo(() => {
    const result = {};

    entries.forEach((entry) => {
      result[`${entry.weekday}-${entry.period}`] = entry;
    });

    return result;
  }, [entries]);

  const refreshCurrentTimetable = async () => {
    if (!currentTimetable?.id) return;

    const response = await timetableService.getTimetable(
      schoolId,
      currentTimetable.id
    );

    setCurrentTimetable(response);
  };

  const refreshBuilder = async () => {
    try {
      setRefreshing(true);
      setError('');

      await loadPeriods();

      if (currentTimetable?.id) {
        await refreshCurrentTimetable();
      }

      setSuccess('Timetable periods refreshed successfully.');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setRefreshing(false);
    }
  };

  const openNewEntry = (weekday, period) => {
    if (
      !currentTimetable ||
      currentTimetable.status !== 'draft' ||
      String(period.period_type).toLowerCase() !== 'lesson'
    ) {
      return;
    }

    setEditingEntry(null);

    setEntryForm({
      ...emptyEntryForm,
      weekday: String(weekday),
      period: String(period.id),
    });

    setEntryError('');
    setShowEntryModal(true);
  };

  const openEditEntry = (entry) => {
    if (!currentTimetable || currentTimetable.status !== 'draft') return;

    setEditingEntry(entry);

    setEntryForm({
      weekday: String(entry.weekday),
      period: String(entry.period),
      subject_name: entry.subject_name || '',
      classroom: entry.classroom ? String(entry.classroom) : '',
    });

    setEntryError('');
    setShowEntryModal(true);
  };

  const closeEntryModal = () => {
    if (saving) return;

    setShowEntryModal(false);
    setEditingEntry(null);
    setEntryError('');
  };

  const createTimetable = async () => {
    if (!selectedClass || !selectedTerm) {
      setError('Select an academic term and class first.');
      return;
    }

    try {
      setSaving(true);
      setError('');
      setSuccess('');

      const response = await timetableService.createTimetable(schoolId, {
        school_class: selectedClass,
        term: selectedTerm,
      });

      setTimetables((previous) => [...previous, response]);
      setCurrentTimetable(response);
      setSuccess('Draft timetable created successfully.');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleEntrySubmit = async (event) => {
    event.preventDefault();

    if (!currentTimetable?.id) return;

    const subjectName = entryForm.subject_name.trim();

    if (!subjectName) {
      setEntryError('Enter a subject name.');
      return;
    }

    try {
      setSaving(true);
      setEntryError('');
      setError('');
      setSuccess('');

      const payload = {
        weekday: Number(entryForm.weekday),
        period: entryForm.period,
        subject_name: subjectName,
        classroom: entryForm.classroom || null,
      };

      if (editingEntry) {
        await timetableService.updateEntry(
          schoolId,
          currentTimetable.id,
          editingEntry.id,
          payload
        );

        setSuccess('Lesson updated successfully.');
      } else {
        await timetableService.createEntry(
          schoolId,
          currentTimetable.id,
          payload
        );

        setSuccess('Lesson added successfully.');
      }

      setShowEntryModal(false);
      setEditingEntry(null);

      await refreshCurrentTimetable();
    } catch (err) {
      setEntryError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteEntry = async () => {
    if (!editingEntry || !currentTimetable?.id) return;

    const confirmed = window.confirm(
      'Are you sure you want to delete this lesson?'
    );

    if (!confirmed) return;

    try {
      setSaving(true);
      setEntryError('');

      await timetableService.deleteEntry(
        schoolId,
        currentTimetable.id,
        editingEntry.id
      );

      setShowEntryModal(false);
      setEditingEntry(null);
      setSuccess('Lesson deleted successfully.');

      await refreshCurrentTimetable();
    } catch (err) {
      setEntryError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handlePublish = async () => {
    if (!currentTimetable?.id) return;

    const confirmed = window.confirm(
      'Publish this timetable? It will become visible to the relevant school users.'
    );

    if (!confirmed) return;

    try {
      setSaving(true);
      setError('');
      setSuccess('');

      const response = await timetableService.publishTimetable(
        schoolId,
        currentTimetable.id
      );

      setCurrentTimetable(response);

      setTimetables((previous) =>
        previous.map((item) =>
          item.id === response.id ? response : item
        )
      );

      setSuccess('Timetable published successfully.');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleReturnToDraft = async () => {
    if (!currentTimetable?.id) return;

    const confirmed = window.confirm(
      'Return this timetable to draft? It will no longer be available as a published timetable.'
    );

    if (!confirmed) return;

    try {
      setSaving(true);
      setError('');
      setSuccess('');

      const response = await timetableService.returnToDraft(
        schoolId,
        currentTimetable.id
      );

      setCurrentTimetable(response);

      setTimetables((previous) =>
        previous.map((item) =>
          item.id === response.id ? response : item
        )
      );

      setSuccess('Timetable returned to draft successfully.');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="timetable-builder-page">
        <div className="builder-loading">
          <RefreshCw size={25} className="builder-spinner" />
          <p>Loading timetable builder...</p>
        </div>
      </div>
    );
  }

  if (permissionChecked && !canView) {
    return (
      <div className="timetable-builder-page">
        <button
          type="button"
          className="builder-back-button"
          onClick={() => navigate(-1)}
        >
          <ArrowLeft size={17} />
          Go back
        </button>

        <div className="builder-access-denied">
          <LockKeyhole size={30} />
          <h2>Access restricted</h2>
          <p>
            You do not have permission to build or manage timetables in
            this school. Contact your school administrator if you need
            access.
          </p>
        </div>
      </div>
    );
  }

  const isPublished = currentTimetable?.status === 'published';

  return (
    <div className="timetable-builder-page">
      <header className="builder-page-header">
        <button
          type="button"
          className="builder-back-button"
          onClick={() =>
            canManage
              ? navigate(`/schools/${schoolId}/timetable`)
              : navigate(-1)
          }
        >
          <ArrowLeft size={17} />
          {canManage ? 'Timetable configuration' : 'Go back'}
        </button>

        <div className="builder-heading-row">
          <div>
            <span className="builder-eyebrow">ACADEMIC MANAGEMENT</span>
            <h1>Weekly Timetable Builder</h1>
            <p>
              {canManage
                ? 'Create and manage lesson schedules for each class.'
                : 'View published lesson schedules for each class.'}
            </p>
          </div>

          {currentTimetable && (
            <div className="builder-heading-status">
              <StatusBadge status={currentTimetable.status} />
            </div>
          )}
        </div>
      </header>

      {success && (
        <div className="builder-success-message">
          <CheckCircle2 size={17} />
          <span>{success}</span>
          <button type="button" onClick={() => setSuccess('')}>
            <X size={15} />
          </button>
        </div>
      )}

      {error && (
        <div className="builder-error-message">
          <AlertCircle size={17} />
          <span>{error}</span>
          <button type="button" onClick={() => setError('')}>
            <X size={15} />
          </button>
        </div>
      )}

      <section className="builder-selection-panel">
        <div className="builder-selection-heading">
          <div className="builder-selection-icon">
            <CalendarDays size={20} />
          </div>

          <div>
            <h2>Timetable details</h2>
            <p>Select the academic session, term and class.</p>
          </div>
        </div>

        <div className="builder-selection-grid">
          <label>
            Academic session
            <select
              value={selectedSession}
              onChange={(event) => {
                setSelectedSession(event.target.value);
                setSelectedTerm('');
                setCurrentTimetable(null);
              }}
            >
              <option value="">Select session</option>

              {sessions.map((session) => (
                <option key={session.id} value={session.id}>
                  {getRecordName(session)}
                </option>
              ))}
            </select>
          </label>

          <label>
            Academic term
            <select
              value={selectedTerm}
              onChange={(event) => {
                setSelectedTerm(event.target.value);
                setCurrentTimetable(null);
              }}
              disabled={!selectedSession || loadingTerms}
            >
              <option value="">
                {loadingTerms ? 'Loading terms...' : 'Select term'}
              </option>

              {terms.map((term) => (
                <option key={term.id} value={term.id}>
                  {getRecordName(term)}
                </option>
              ))}
            </select>
          </label>

          <label>
            Class
            <select
              value={selectedClass}
              onChange={(event) => {
                setSelectedClass(event.target.value);
                setCurrentTimetable(null);
              }}
            >
              <option value="">Select class</option>

              {classes.map((schoolClass) => (
                <option key={schoolClass.id} value={schoolClass.id}>
                  {getRecordName(schoolClass)}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="builder-selection-footer">
          <div className="builder-selection-summary">
            {selectedClassRecord && selectedTermRecord ? (
              <>
                <span>
                  <BookOpen size={14} />
                  {getRecordName(selectedClassRecord)}
                </span>

                <span>
                  <CalendarDays size={14} />
                  {getRecordName(selectedTermRecord)}
                </span>
              </>
            ) : (
              <span>Select all three fields to continue.</span>
            )}
          </div>

          {canManage && !currentTimetable && selectedClass && selectedTerm && (
            <button
              type="button"
              className="builder-primary-button"
              onClick={createTimetable}
              disabled={saving}
            >
              <Plus size={16} />
              {saving ? 'Creating...' : 'Create timetable'}
            </button>
          )}
        </div>
      </section>

      {currentTimetable ? (
        <section className="builder-schedule-panel">
          <div className="builder-schedule-header">
            <div>
              <span className="builder-eyebrow">WEEKLY SCHEDULE</span>

              <h2>
                {currentTimetable.class_name ||
                  getRecordName(selectedClassRecord)}
              </h2>

              <p>
                {currentTimetable.term_name ||
                  getRecordName(selectedTermRecord)}
                {' · '}
                {entries.length} {entries.length === 1 ? 'lesson' : 'lessons'}
              </p>
            </div>

            <div className="builder-schedule-actions">
              <button
                type="button"
                className="builder-refresh-button"
                onClick={refreshBuilder}
                disabled={refreshing}
                title="Refresh periods and timetable"
              >
                <RefreshCw
                  size={16}
                  className={refreshing ? 'builder-spinner' : ''}
                />
              </button>

            {canManage && (
              isPublished ? (
                <button
                  type="button"
                  className="builder-secondary-button"
                  onClick={handleReturnToDraft}
                  disabled={saving}
                >
                  <RotateCcw size={16} />
                  Return to draft
                </button>
              ) : (
                <button
                  type="button"
                  className="builder-publish-button"
                  onClick={handlePublish}
                  disabled={saving || entries.length === 0}
                  title={
                    entries.length === 0
                      ? 'Add at least one lesson before publishing'
                      : 'Publish timetable'
                  }
                >
                  <Send size={16} />
                  {saving ? 'Processing...' : 'Publish timetable'}
                </button>
              )
              )}
            </div>
          </div>

          {isPublished && (
            <div className="builder-published-notice">
              <LockKeyhole size={16} />
              This timetable is published and read-only. Return it to draft
              before making changes.
            </div>
          )}

          {periods.length === 0 ? (
            <div className="builder-empty-state">
              <Clock3 size={28} />
              <h3>No active timetable periods</h3>
              <p>
                {canManage
                  ? 'Add and activate periods in timetable configuration before building the weekly schedule.'
                  : 'Your school has not configured any active timetable periods yet.'}
              </p>

              {canManage && (
                <button
                  type="button"
                  className="builder-secondary-button"
                  onClick={() => navigate(`/schools/${schoolId}/timetable`)}
                >
                  Configure timetable periods
                </button>
              )}
            </div>
          ) : (
            <div className="builder-grid-scroll">
              <div
                className="builder-week-grid"
                style={{
                  gridTemplateColumns: `112px repeat(${periods.length}, minmax(150px, 1fr))`,
                }}
              >
                <div className="builder-grid-corner">
                  <CalendarDays size={15} />
                  <span>Day</span>
                </div>

                {periods.map((period) => {
                  const periodType = String(
                    period.period_type || ''
                  ).toLowerCase();

                  return (
                    <div
                      className={`builder-period-heading builder-period-heading-${periodType}`}
                      key={period.id}
                    >
                      <strong>{period.name}</strong>
                      <span>
                        {formatTime(period.start_time)}
                        {' – '}
                        {formatTime(period.end_time)}
                      </span>
                      <small>{getPeriodTypeLabel(periodType)}</small>
                    </div>
                  );
                })}

                {weekdays.map((day) => (
                  <div className="builder-day-row" key={day.value}>
                    <div className="builder-day-label">
                      <strong>{day.label}</strong>
                      <span>{day.short}</span>
                    </div>

                    {periods.map((period) => {
                      const periodType = String(
                        period.period_type || ''
                      ).toLowerCase();

                      const isLessonPeriod = periodType === 'lesson';

                      const entry =
                        entriesBySlot[`${day.value}-${period.id}`];

                      return (
                        <div
                          className={`builder-slot ${
                            !isLessonPeriod ? 'builder-slot-non-lesson' : ''
                          }`}
                          key={period.id}
                        >
                          {entry ? (
                            canManage ? (
                              <button
                                type="button"
                                className={`builder-lesson-card ${
                                  isPublished ? 'is-published' : ''
                                }`}
                                onClick={() => openEditEntry(entry)}
                                disabled={isPublished}
                                title={isPublished ? 'Published lesson' : 'Edit lesson'}
                              >
                                <strong>{entry.subject_name}</strong>

                                {entry.classroom_name && (
                                  <span>
                                    <MapPin size={12} />
                                    {entry.classroom_name}
                                  </span>
                                )}

                                {!isPublished && (
                                  <span className="builder-edit-hint">
                                    <Pencil size={11} />
                                    Edit lesson
                                  </span>
                                )}
                              </button>
                            ) : (
                              <div className="builder-lesson-card is-published">
                                <strong>{entry.subject_name}</strong>

                                {entry.classroom_name && (
                                  <span>
                                    <MapPin size={12} />
                                    {entry.classroom_name}
                                  </span>
                                )}
                              </div>
                            )
                          ) : isLessonPeriod && canManage ? (
                            <button
                              type="button"
                              className="builder-add-slot"
                              onClick={() => openNewEntry(day.value, period)}
                              disabled={isPublished}
                              aria-label={`Add lesson on ${day.label}, ${period.name}`}
                            >
                              <Plus size={17} />
                              <span>Add lesson</span>
                            </button>
                          ) : !isLessonPeriod ? (
                            <div
                              className={`builder-non-lesson-cell builder-non-lesson-${periodType}`}
                              aria-label={`${getPeriodTypeLabel(periodType)} on ${day.label}`}
                            >
                              <span>{getPeriodTypeLabel(periodType)}</span>
                            </div>
                          ) : null}
                        </div>
                      );
                    })}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="builder-grid-footer">
            <span>
              <span className="builder-legend-dot draft" />
              Draft timetable
            </span>

            <span>
              <span className="builder-legend-dot published" />
              Published timetable
            </span>

            <span>
              <Clock3 size={13} />
              Times follow the school's configured periods.
            </span>
          </div>
        </section>
      ) : (
        <section className="builder-empty-selection">
          <div className="builder-empty-icon">
            <CalendarDays size={30} />
          </div>

          <h2>
            {selectedTerm && selectedClass
            ? canManage
              ? 'No timetable created yet'
              : 'No published timetable available'
            : 'Select a class and term'}
          </h2>

          <p>
            {selectedTerm && selectedClass
              ? canManage
                ? 'Create a timetable to start adding lessons to the weekly schedule.'
                : 'No published timetable is available for this class and term.'
              : 'Choose an academic session, term and class above to view or create its timetable.'}
          </p>

          {canManage && selectedTerm && selectedClass && (
            <button
              type="button"
              className="builder-primary-button"
              onClick={createTimetable}
              disabled={saving}
            >
              <Plus size={16} />
              {saving ? 'Creating...' : 'Create timetable'}
            </button>
          )}
        </section>
      )}

      {canManage && showEntryModal && (
        <EntryModal
          editingEntry={editingEntry}
          form={entryForm}
          setForm={setEntryForm}
          periods={lessonPeriods}
          classrooms={classrooms}
          saving={saving}
          error={entryError}
          onClose={closeEntryModal}
          onSubmit={handleEntrySubmit}
          onDelete={handleDeleteEntry}
        />
      )}
    </div>
  );
}

export default TimetableBuilderPage;
