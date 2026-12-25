
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Clock3,
  Plus,
  RefreshCw,
  Pencil,
  X,
  AlertCircle,
  CheckCircle2,
  CalendarDays,
  Check,
  Power,
} from 'lucide-react';

import timetableService from '../../services/timetableService';
import schoolCalendarService from '../../services/schoolCalendarService';
import './TimetablePage.css';

const emptyPeriodForm = {
  name: '',
  period_type: 'lesson',
  start_time: '',
  end_time: '',
  order: 1,
  is_active: true,
};

const periodTypeLabels = {
  lesson: 'Lesson',
  break: 'Break',
  assembly: 'Assembly',
  other: 'Other',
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
    const firstError = Object.values(data)
      .flat(Infinity)
      .find((item) => typeof item === 'string');

    if (firstError) return firstError;
  }

  if (error?.response?.status === 403) {
    return 'You do not have permission to manage timetable settings.';
  }

  if (error?.response?.status === 404) {
    return 'The requested record could not be found.';
  }

  return 'Something went wrong. Please try again.';
}

function formatTime(value) {
  if (!value) return '—';

  const [hours, minutes] = value.split(':');
  const hour = Number(hours);

  if (Number.isNaN(hour)) return value;

  const suffix = hour >= 12 ? 'PM' : 'AM';
  const formattedHour = hour % 12 || 12;

  return `${formattedHour}:${minutes} ${suffix}`;
}

function StatusBadge({ active }) {
  return (
    <span
      className={`timetable-status ${
        active ? 'timetable-status-active' : 'timetable-status-inactive'
      }`}
    >
      {active ? 'Active' : 'Inactive'}
    </span>
  );
}

function Modal({ title, description, onClose, children }) {
  return (
    <div
      className="timetable-modal-overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="timetable-modal">
        <div className="timetable-modal-heading">
          <div>
            <span>TIMETABLE CONFIGURATION</span>
            <h2>{title}</h2>
            <p>{description}</p>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
          >
            <X size={19} />
          </button>
        </div>

        {children}
      </div>
    </div>
  );
}

function TimetablePage() {
  const { schoolId } = useParams();
  const navigate = useNavigate();

  const [periods, setPeriods] = useState([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [permissionChecked, setPermissionChecked] = useState(false);
  const [canManage, setCanManage] = useState(false);

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [showForm, setShowForm] = useState(false);
  const [editingRecord, setEditingRecord] = useState(null);
  const [formError, setFormError] = useState('');

  const [periodForm, setPeriodForm] = useState(emptyPeriodForm);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const permissionResponse =
        await schoolCalendarService.getMyPermissions(schoolId);

      const permissions = getArray(permissionResponse?.permissions);
      const managePermission = permissions.find(
        (permission) => permission.permission === 'timetables.manage'
      );

      const allowed = managePermission?.effective_access === true;

      setCanManage(allowed);
      setPermissionChecked(true);

      if (!allowed) {
        setPeriods([]);
        return;
      }

      const periodResponse = await timetableService.getPeriods(schoolId);

      setPeriods(getArray(periodResponse));
    } catch (err) {
      setError(getErrorMessage(err));
      setPermissionChecked(true);
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const activePeriods = useMemo(
    () => periods.filter((item) => item.is_active),
    [periods]
  );

  const lessonPeriods = useMemo(
    () => activePeriods.filter((item) => item.period_type === 'lesson'),
    [activePeriods]
  );

  const openPeriodForm = (record = null) => {
    setEditingRecord(record);

    setPeriodForm(
      record
        ? {
            name: record.name || '',
            period_type: record.period_type || 'lesson',
            start_time: record.start_time?.slice(0, 5) || '',
            end_time: record.end_time?.slice(0, 5) || '',
            order: record.order ?? 1,
            is_active: Boolean(record.is_active),
          }
        : {
            ...emptyPeriodForm,
            order: periods.length
              ? Math.max(...periods.map((item) => Number(item.order) || 0)) + 1
              : 1,
          }
    );

    setFormError('');
    setShowForm(true);
  };

  const closeForm = () => {
    if (saving) return;

    setShowForm(false);
    setEditingRecord(null);
    setFormError('');
  };

  const handlePeriodChange = (event) => {
    const { name, value, type, checked } = event.target;

    setPeriodForm((previous) => ({
      ...previous,
      [name]: type === 'checkbox' ? checked : value,
    }));
  };

  const handlePeriodSubmit = async (event) => {
    event.preventDefault();

    try {
      setSaving(true);
      setFormError('');
      setSuccess('');

      const payload = {
        ...periodForm,
        order: Number(periodForm.order),
      };

      if (editingRecord) {
        await timetableService.updatePeriod(
          schoolId,
          editingRecord.id,
          payload
        );
        setSuccess('Lesson period updated successfully.');
      } else {
        await timetableService.createPeriod(schoolId, payload);
        setSuccess('Lesson period created successfully.');
      }

      setShowForm(false);
      setEditingRecord(null);
      await loadData();
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const togglePeriodStatus = async (period) => {
    try {
      setError('');
      setSuccess('');

      await timetableService.updatePeriod(
        schoolId,
        period.id,
        { is_active: !period.is_active }
      );

      setSuccess(
        period.is_active
          ? 'Lesson period deactivated successfully.'
          : 'Lesson period activated successfully.'
      );

      await loadData();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  if (loading && !permissionChecked) {
    return (
      <div className="timetable-directory">
        <div className="timetable-loading">
          <RefreshCw className="timetable-spinner" size={26} />
          <p>Loading timetable configuration...</p>
        </div>
      </div>
    );
  }

  if (permissionChecked && !canManage) {
    return (
      <div className="timetable-directory">
        <header className="timetable-directory-header">
          <button
            type="button"
            className="timetable-back-button"
            onClick={() => navigate(`/schools/${schoolId}`)}
          >
            <ArrowLeft size={17} />
            Back to overview
          </button>

          <div className="timetable-header-main">
            <div>
              <span className="timetable-eyebrow">SCHOOL MANAGEMENT</span>
              <h1>Timetable Management</h1>
              <p>Manage your school's lesson periods.</p>
            </div>
          </div>
        </header>

        <div className="timetable-access-denied">
          <div className="timetable-empty-icon">
            <AlertCircle size={27} />
          </div>
          <h2>Access restricted</h2>
          <p>
            You do not have permission to manage timetable configuration
            in this school. Contact your school administrator if you
            believe you should have access.
          </p>
          <button
            type="button"
            className="timetable-primary-button"
            onClick={() => navigate(`/schools/${schoolId}`)}
          >
            Back to overview
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="timetable-directory">
      <header className="timetable-directory-header">
        <button
          type="button"
          className="timetable-back-button"
          onClick={() => navigate(`/schools/${schoolId}`)}
        >
          <ArrowLeft size={17} />
          Back to overview
        </button>

        <div className="timetable-header-main">
          <div>
            <span className="timetable-eyebrow">SCHOOL MANAGEMENT</span>
            <h1>Timetable Management</h1>
            <p>
              Configure your school's daily lesson periods.
            </p>
          </div>

          <div className="timetable-header-actions">
            <button
              type="button"
              className="timetable-add-button"
              onClick={() =>
                navigate(`/schools/${schoolId}/timetable/builder`)
              }
            >
              <CalendarDays size={17} />
              Weekly timetable builder
            </button>

            <button
              type="button"
              className="timetable-add-button"
              onClick={() => openPeriodForm()}
            >
              <Plus size={17} />
              Add lesson period
            </button>
          </div>
        </div>
      </header>

      {success && (
        <div className="timetable-success-message">
          <CheckCircle2 size={17} />
          <span>{success}</span>
          <button type="button" onClick={() => setSuccess('')}>
            <X size={15} />
          </button>
        </div>
      )}

      {error && (
        <div className="timetable-error">
          <AlertCircle size={17} />
          <span>{error}</span>
          <button type="button" onClick={loadData}>
            Try again
          </button>
        </div>
      )}

      <section className="timetable-stat-grid">
        <div className="timetable-stat-card">
          <div className="timetable-stat-icon purple">
            <Clock3 size={21} />
          </div>
          <div>
            <span>Total periods</span>
            <strong>{periods.length}</strong>
          </div>
        </div>

        <div className="timetable-stat-card">
          <div className="timetable-stat-icon green">
            <Check size={21} />
          </div>
          <div>
            <span>Active periods</span>
            <strong>{activePeriods.length}</strong>
          </div>
        </div>

        <div className="timetable-stat-card">
          <div className="timetable-stat-icon orange">
            <CalendarDays size={21} />
          </div>
          <div>
            <span>Lesson periods</span>
            <strong>{lessonPeriods.length}</strong>
          </div>
        </div>
      </section>

      <section className="timetable-panel">
        <div className="timetable-panel-heading">
          <div>
            <h2>Lesson periods</h2>
            <p>
              Set the daily schedule used when building class timetables.
            </p>
          </div>

          <button
            type="button"
            className="timetable-refresh-button"
            onClick={loadData}
            disabled={loading}
            title="Refresh records"
          >
            <RefreshCw
              size={17}
              className={loading ? 'timetable-spinner' : ''}
            />
          </button>
        </div>

        {loading ? (
          <div className="timetable-loading">
            <RefreshCw className="timetable-spinner" size={25} />
            <p>Loading timetable records...</p>
          </div>
        ) : periods.length === 0 ? (
          <div className="timetable-empty">
            <div className="timetable-empty-icon">
              <Clock3 size={27} />
            </div>
            <h3>No lesson periods yet</h3>
            <p>
              Create your school's daily periods before building
              class timetables.
            </p>
            <button
              type="button"
              className="timetable-add-button"
              onClick={() => openPeriodForm()}
            >
              <Plus size={17} />
              Add first period
            </button>
          </div>
        ) : (
          <div className="timetable-table-wrapper">
            <table className="timetable-table">
              <thead>
                <tr>
                  <th>Order</th>
                  <th>Period name</th>
                  <th>Type</th>
                  <th>Start time</th>
                  <th>End time</th>
                  <th>Duration</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {[...periods]
                  .sort((a, b) => Number(a.order) - Number(b.order))
                  .map((period) => {
                    const start = period.start_time?.slice(0, 5);
                    const end = period.end_time?.slice(0, 5);

                    let duration = '—';

                    if (start && end) {
                      const [sh, sm] = start.split(':').map(Number);
                      const [eh, em] = end.split(':').map(Number);
                      const minutes = (eh * 60 + em) - (sh * 60 + sm);

                      if (minutes > 0) {
                        duration = `${minutes} mins`;
                      }
                    }

                    return (
                      <tr key={period.id}>
                        <td>{period.order}</td>
                        <td>
                          <strong>{period.name}</strong>
                        </td>
                        <td>
                          <span className="timetable-type">
                            {periodTypeLabels[period.period_type] ||
                              period.period_type}
                          </span>
                        </td>
                        <td>{formatTime(period.start_time)}</td>
                        <td>{formatTime(period.end_time)}</td>
                        <td>{duration}</td>
                        <td>
                          <StatusBadge active={period.is_active} />
                        </td>
                        <td>
                          <div className="timetable-row-actions">
                            <button
                              type="button"
                              className="timetable-view-button"
                              onClick={() => openPeriodForm(period)}
                            >
                              <Pencil size={14} />
                              Edit
                            </button>
                            <button
                              type="button"
                              className="timetable-view-button"
                              onClick={() => togglePeriodStatus(period)}
                              title={
                                period.is_active
                                  ? 'Deactivate period'
                                  : 'Activate period'
                              }
                            >
                              <Power size={14} />
                              {period.is_active ? 'Deactivate' : 'Activate'}
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
              </tbody>
            </table>

            <div className="timetable-table-footer">
              Showing {periods.length} lesson periods
            </div>
          </div>
        )}
      </section>

      {showForm && (
        <Modal
          title={`${editingRecord ? 'Edit' : 'Add'} lesson period`}
          description="Enter the information below to continue."
          onClose={closeForm}
        >
          {formError && (
            <div className="timetable-form-error">
              <AlertCircle size={17} />
              {formError}
            </div>
          )}

          <form onSubmit={handlePeriodSubmit}>
            <div className="timetable-form-grid">
              <label className="timetable-form-full">
                Period name *
                <input
                  name="name"
                  value={periodForm.name}
                  onChange={handlePeriodChange}
                  placeholder="e.g. Period 1"
                  required
                />
              </label>

              <label>
                Period type *
                <select
                  name="period_type"
                  value={periodForm.period_type}
                  onChange={handlePeriodChange}
                  required
                >
                  {Object.entries(periodTypeLabels).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Display order *
                <input
                  type="number"
                  name="order"
                  min="1"
                  value={periodForm.order}
                  onChange={handlePeriodChange}
                  required
                />
              </label>

              <label>
                Start time *
                <input
                  type="time"
                  name="start_time"
                  value={periodForm.start_time}
                  onChange={handlePeriodChange}
                  required
                />
              </label>

              <label>
                End time *
                <input
                  type="time"
                  name="end_time"
                  value={periodForm.end_time}
                  onChange={handlePeriodChange}
                  required
                />
              </label>

              <label className="timetable-checkbox-field timetable-form-full">
                <input
                  type="checkbox"
                  name="is_active"
                  checked={Boolean(periodForm.is_active)}
                  onChange={handlePeriodChange}
                />
                Active period
              </label>
            </div>

            <div className="timetable-form-actions">
              <button
                type="button"
                className="timetable-cancel-button"
                onClick={closeForm}
                disabled={saving}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="timetable-primary-button"
                disabled={saving}
              >
                {saving
                  ? 'Saving...'
                  : editingRecord
                    ? 'Save changes'
                    : 'Create period'}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}

export default TimetablePage;
