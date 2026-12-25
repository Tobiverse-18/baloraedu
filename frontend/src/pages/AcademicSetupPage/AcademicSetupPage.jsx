
import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CalendarDays,
  GraduationCap,
  Layers,
  Plus,
  RefreshCw,
  Pencil,
  X,
  AlertCircle,
  CheckCircle2,
  BookOpen,
} from 'lucide-react';

import academicService from '../../services/academicService';
import './AcademicSetupPage.css';

const tabs = [
  { id: 'sessions', label: 'Sessions', icon: CalendarDays },
  { id: 'terms', label: 'Terms', icon: BookOpen },
  { id: 'levels', label: 'Class Levels', icon: Layers },
  { id: 'classes', label: 'Classes', icon: GraduationCap },
];

const categories = [
  { value: 'creche', label: 'Creche' },
  { value: 'nursery', label: 'Nursery' },
  { value: 'primary', label: 'Primary' },
  { value: 'junior_secondary', label: 'Junior Secondary' },
  { value: 'senior_secondary', label: 'Senior Secondary' },
  { value: 'other', label: 'Other' },
];

const emptyForms = {
  sessions: {
    name: '',
    start_date: '',
    end_date: '',
    is_current: false,
  },
  terms: {
    session: '',
    name: '',
    term_number: 1,
    start_date: '',
    end_date: '',
    is_current: false,
  },
  levels: {
    name: '',
    category: 'primary',
    display_order: 1,
    is_active: true,
  },
  classes: {
    class_level: '',
    section_name: '',
    capacity: '',
    is_active: true,
  },
};

const sectionTitles = {
  sessions: 'Academic Sessions',
  terms: 'Academic Terms',
  levels: 'Class Levels',
  classes: 'Classes',
};

const sectionDescriptions = {
  sessions: 'Create and manage your school academic years.',
  terms: 'Organise academic sessions into terms.',
  levels: 'Define the educational levels offered by your school.',
  classes: 'Create individual classes and sections for each level.',
};

function getArray(response) {
  const payload = response?.data ?? response;

  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.results)) return payload.results;
  if (Array.isArray(payload?.data)) return payload.data;

  return [];
}

function getErrorMessage(error) {
  const data = error.response?.data;

  if (data?.detail) return data.detail;

  if (data && typeof data === 'object') {
    const firstError = Object.values(data).flat()[0];
    if (firstError) return String(firstError);
  }

  if (error.response?.status === 403) {
    return 'You do not have permission to manage academic settings.';
  }

  return 'Something went wrong. Please try again.';
}

function AcademicSetupPage() {
  const { schoolId } = useParams();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState('sessions');

  const [sessions, setSessions] = useState([]);
  const [terms, setTerms] = useState([]);
  const [levels, setLevels] = useState([]);
  const [classes, setClasses] = useState([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [showForm, setShowForm] = useState(false);
  const [editingRecord, setEditingRecord] = useState(null);
  const [form, setForm] = useState(emptyForms.sessions);
  const [formError, setFormError] = useState('');

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const [
        sessionResponse,
        termResponse,
        levelResponse,
        classResponse,
      ] = await Promise.all([
        academicService.getSessions(schoolId),
        academicService.getTerms(schoolId),
        academicService.getClassLevels(schoolId),
        academicService.getClasses(schoolId),
      ]);

      setSessions(getArray(sessionResponse));
      setTerms(getArray(termResponse));
      setLevels(getArray(levelResponse));
      setClasses(getArray(classResponse));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const getRecords = () => {
    if (activeTab === 'sessions') return sessions;
    if (activeTab === 'terms') return terms;
    if (activeTab === 'levels') return levels;
    return classes;
  };

  const openCreateForm = () => {
    const defaults = { ...emptyForms[activeTab] };

    if (activeTab === 'terms') {
      defaults.session =
        sessions.find((item) => item.is_current)?.id ||
        sessions[0]?.id ||
        '';
    }

    if (activeTab === 'classes') {
      defaults.class_level = levels[0]?.id || '';
    }

    setEditingRecord(null);
    setForm(defaults);
    setFormError('');
    setShowForm(true);
  };

  const openEditForm = (record) => {
    const editable = { ...record };

    if (activeTab === 'classes') {
      editable.class_level =
        typeof record.class_level === 'object'
          ? record.class_level.id
          : record.class_level;
    }

    if (activeTab === 'terms') {
      editable.session =
        typeof record.session === 'object'
          ? record.session.id
          : record.session;
    }

    setEditingRecord(record);
    setForm({
      ...emptyForms[activeTab],
      ...editable,
      capacity:
        editable.capacity === null || editable.capacity === undefined
          ? ''
          : editable.capacity,
    });
    setFormError('');
    setShowForm(true);
  };

  const handleChange = (event) => {
    const { name, value, type, checked } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: type === 'checkbox' ? checked : value,
    }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    try {
      setSaving(true);
      setFormError('');
      setSuccess('');

      const payload = { ...form };

      if (activeTab === 'classes') {
        payload.capacity =
          payload.capacity === '' ? null : Number(payload.capacity);
      }

      if (activeTab === 'levels') {
        payload.display_order = Number(payload.display_order);
      }

      if (activeTab === 'terms') {
        payload.term_number = Number(payload.term_number);
      }

      if (editingRecord) {
        if (activeTab === 'sessions') {
          await academicService.updateSession(
            schoolId,
            editingRecord.id,
            payload
          );
        } else if (activeTab === 'terms') {
          await academicService.updateTerm(
            schoolId,
            editingRecord.id,
            payload
          );
        } else if (activeTab === 'levels') {
          await academicService.updateClassLevel(
            schoolId,
            editingRecord.id,
            payload
          );
        } else {
          await academicService.updateClass(
            schoolId,
            editingRecord.id,
            payload
          );
        }

        setSuccess('Record updated successfully.');
      } else {
        if (activeTab === 'sessions') {
          await academicService.createSession(schoolId, payload);
        } else if (activeTab === 'terms') {
          await academicService.createTerm(schoolId, payload);
        } else if (activeTab === 'levels') {
          await academicService.createClassLevel(schoolId, payload);
        } else {
          await academicService.createClass(schoolId, payload);
        }

        setSuccess('Record created successfully.');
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

  const formatDate = (value) => {
    if (!value) return '—';

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return '—';

    return date.toLocaleDateString('en-NG', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  };

  const getRecordName = (record) => {
    if (activeTab === 'sessions') return record.name;
    if (activeTab === 'terms') return record.name;
    if (activeTab === 'levels') return record.name;
    return record.full_name || record.class_level_name || 'Class';
  };

  const renderFormFields = () => {
    if (activeTab === 'sessions') {
      return (
        <>
          <label>
            Session name *
            <input
              name="name"
              value={form.name}
              onChange={handleChange}
              placeholder="e.g. 2026/2027"
              required
            />
          </label>

          <label>
            Start date *
            <input
              type="date"
              name="start_date"
              value={form.start_date}
              onChange={handleChange}
              required
            />
          </label>

          <label>
            End date *
            <input
              type="date"
              name="end_date"
              value={form.end_date}
              onChange={handleChange}
              required
            />
          </label>

          <label className="academic-checkbox-field">
            <input
              type="checkbox"
              name="is_current"
              checked={Boolean(form.is_current)}
              onChange={handleChange}
            />
            Set as current academic session
          </label>
        </>
      );
    }

    if (activeTab === 'terms') {
      return (
        <>
          <label>
            Academic session *
            <select
              name="session"
              value={form.session}
              onChange={handleChange}
              required
            >
              <option value="">Select session</option>
              {sessions.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>

          <label>
            Term name *
            <input
              name="name"
              value={form.name}
              onChange={handleChange}
              placeholder="e.g. First Term"
              required
            />
          </label>

          <label>
            Term number *
            <input
              type="number"
              name="term_number"
              min="1"
              value={form.term_number}
              onChange={handleChange}
              required
            />
          </label>

          <label>
            Start date *
            <input
              type="date"
              name="start_date"
              value={form.start_date}
              onChange={handleChange}
              required
            />
          </label>

          <label>
            End date *
            <input
              type="date"
              name="end_date"
              value={form.end_date}
              onChange={handleChange}
              required
            />
          </label>

          <label className="academic-checkbox-field">
            <input
              type="checkbox"
              name="is_current"
              checked={Boolean(form.is_current)}
              onChange={handleChange}
            />
            Set as current term
          </label>
        </>
      );
    }

    if (activeTab === 'levels') {
      return (
        <>
          <label>
            Class level name *
            <input
              name="name"
              value={form.name}
              onChange={handleChange}
              placeholder="e.g. Primary 1"
              required
            />
          </label>

          <label>
            Category *
            <select
              name="category"
              value={form.category}
              onChange={handleChange}
              required
            >
              {categories.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>

          <label>
            Display order
            <input
              type="number"
              name="display_order"
              min="0"
              value={form.display_order}
              onChange={handleChange}
            />
          </label>

          <label className="academic-checkbox-field">
            <input
              type="checkbox"
              name="is_active"
              checked={Boolean(form.is_active)}
              onChange={handleChange}
            />
            Active class level
          </label>
        </>
      );
    }

    return (
      <>
        <label>
          Class level *
          <select
            name="class_level"
            value={form.class_level}
            onChange={handleChange}
            required
          >
            <option value="">Select class level</option>
            {levels.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>

        <label>
          Section name
          <input
            name="section_name"
            value={form.section_name}
            onChange={handleChange}
            placeholder="e.g. A, B or Gold"
          />
        </label>

        <label>
          Student capacity
          <input
            type="number"
            name="capacity"
            min="1"
            value={form.capacity}
            onChange={handleChange}
            placeholder="Leave blank for unlimited"
          />
        </label>

        <label className="academic-checkbox-field">
          <input
            type="checkbox"
            name="is_active"
            checked={Boolean(form.is_active)}
            onChange={handleChange}
          />
          Active class
        </label>
      </>
    );
  };

  const records = getRecords();

  return (
    <div className="academic-page">
      <header className="academic-header">
        <button
          type="button"
          className="academic-back-button"
          onClick={() => navigate(`/schools/${schoolId}`)}
        >
          <ArrowLeft size={18} />
          Back to overview
        </button>

        <div className="academic-heading-row">
          <div>
            <span className="academic-eyebrow">SCHOOL MANAGEMENT</span>
            <h1>Academic Setup</h1>
            <p>
              Configure academic sessions, terms, class levels and classes.
            </p>
          </div>

          <button
            type="button"
            className="academic-primary-button"
            onClick={openCreateForm}
            disabled={
              (activeTab === 'terms' && sessions.length === 0) ||
              (activeTab === 'classes' && levels.length === 0)
            }
          >
            <Plus size={18} />
            Add {activeTab === 'sessions' ? 'session' :
              activeTab === 'terms' ? 'term' :
              activeTab === 'levels' ? 'class level' : 'class'}
          </button>
        </div>
      </header>

      {success && (
        <div className="academic-success">
          <CheckCircle2 size={18} />
          <span>{success}</span>
          <button type="button" onClick={() => setSuccess('')}>
            <X size={16} />
          </button>
        </div>
      )}

      {error && (
        <div className="academic-error">
          <AlertCircle size={18} />
          <span>{error}</span>
          <button type="button" onClick={loadData}>Try again</button>
        </div>
      )}

      <section className="academic-overview">
        <div className="academic-overview-card">
          <CalendarDays size={21} />
          <div>
            <span>Sessions</span>
            <strong>{sessions.length}</strong>
          </div>
        </div>

        <div className="academic-overview-card">
          <BookOpen size={21} />
          <div>
            <span>Terms</span>
            <strong>{terms.length}</strong>
          </div>
        </div>

        <div className="academic-overview-card">
          <Layers size={21} />
          <div>
            <span>Class levels</span>
            <strong>{levels.length}</strong>
          </div>
        </div>

        <div className="academic-overview-card">
          <GraduationCap size={21} />
          <div>
            <span>Classes</span>
            <strong>{classes.length}</strong>
          </div>
        </div>
      </section>

      <section className="academic-panel">
        <div className="academic-tabs">
          {tabs.map((tab) => {
            const Icon = tab.icon;

            return (
              <button
                type="button"
                key={tab.id}
                className={activeTab === tab.id ? 'active' : ''}
                onClick={() => setActiveTab(tab.id)}
              >
                <Icon size={17} />
                {tab.label}
              </button>
            );
          })}
        </div>

        <div className="academic-panel-heading">
          <div>
            <h2>{sectionTitles[activeTab]}</h2>
            <p>{sectionDescriptions[activeTab]}</p>
          </div>

          <button
            type="button"
            className="academic-refresh-button"
            onClick={loadData}
            disabled={loading}
            title="Refresh academic records"
          >
            <RefreshCw size={17} />
          </button>
        </div>

        {loading ? (
          <div className="academic-empty-state">
            <RefreshCw className="academic-spinner" size={25} />
            <p>Loading academic records...</p>
          </div>
        ) : records.length === 0 ? (
          <div className="academic-empty-state">
            <div className="academic-empty-icon">
              <BookOpen size={28} />
            </div>
            <h3>No {sectionTitles[activeTab].toLowerCase()} yet</h3>
            <p>
              {activeTab === 'terms' && sessions.length === 0
                ? 'Create an academic session first before adding terms.'
                : activeTab === 'classes' && levels.length === 0
                  ? 'Create class levels first before adding classes.'
                  : `Start by adding your first ${activeTab === 'levels' ? 'class level' : activeTab.slice(0, -1)}.`}
            </p>

            <button
              type="button"
              className="academic-primary-button"
              onClick={openCreateForm}
              disabled={
                (activeTab === 'terms' && sessions.length === 0) ||
                (activeTab === 'classes' && levels.length === 0)
              }
            >
              <Plus size={17} />
              Add first record
            </button>
          </div>
        ) : (
          <div className="academic-table-wrapper">
            <table className="academic-table">
              <thead>
                <tr>
                  <th>Name</th>

                  {activeTab === 'sessions' && (
                    <>
                      <th>Start date</th>
                      <th>End date</th>
                      <th>Current</th>
                    </>
                  )}

                  {activeTab === 'terms' && (
                    <>
                      <th>Session</th>
                      <th>Term number</th>
                      <th>Start date</th>
                      <th>End date</th>
                      <th>Current</th>
                    </>
                  )}

                  {activeTab === 'levels' && (
                    <>
                      <th>Category</th>
                      <th>Display order</th>
                      <th>Status</th>
                    </>
                  )}

                  {activeTab === 'classes' && (
                    <>
                      <th>Class level</th>
                      <th>Capacity</th>
                      <th>Status</th>
                    </>
                  )}

                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {records.map((record) => (
                  <tr key={record.id}>
                    <td>
                      <strong>{getRecordName(record)}</strong>
                    </td>

                    {activeTab === 'sessions' && (
                      <>
                        <td>{formatDate(record.start_date)}</td>
                        <td>{formatDate(record.end_date)}</td>
                        <td>
                          {record.is_current ? (
                            <span className="academic-badge current">Current</span>
                          ) : '—'}
                        </td>
                      </>
                    )}

                    {activeTab === 'terms' && (
                      <>
                        <td>{record.session_name || '—'}</td>
                        <td>{record.term_number}</td>
                        <td>{formatDate(record.start_date)}</td>
                        <td>{formatDate(record.end_date)}</td>
                        <td>
                          {record.is_current ? (
                            <span className="academic-badge current">Current</span>
                          ) : '—'}
                        </td>
                      </>
                    )}

                    {activeTab === 'levels' && (
                      <>
                        <td>
                          {categories.find(
                            (item) => item.value === record.category
                          )?.label || record.category}
                        </td>
                        <td>{record.display_order}</td>
                        <td>
                          <span className={`academic-badge ${record.is_active ? 'active' : 'inactive'}`}>
                            {record.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                      </>
                    )}

                    {activeTab === 'classes' && (
                      <>
                        <td>{record.class_level_name || '—'}</td>
                        <td>{record.capacity || 'Unlimited'}</td>
                        <td>
                          <span className={`academic-badge ${record.is_active ? 'active' : 'inactive'}`}>
                            {record.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                      </>
                    )}

                    <td>
                      <button
                        type="button"
                        className="academic-edit-button"
                        onClick={() => openEditForm(record)}
                      >
                        <Pencil size={15} />
                        Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {showForm && (
        <div
          className="academic-modal-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !saving) {
              setShowForm(false);
            }
          }}
        >
          <div className="academic-modal">
            <div className="academic-modal-heading">
              <div>
                <span>ACADEMIC CONFIGURATION</span>
                <h2>
                  {editingRecord ? 'Edit' : 'Add'}{' '}
                  {activeTab === 'sessions' ? 'academic session' :
                    activeTab === 'terms' ? 'academic term' :
                    activeTab === 'levels' ? 'class level' : 'class'}
                </h2>
                <p>Enter the details below to continue.</p>
              </div>

              <button
                type="button"
                onClick={() => !saving && setShowForm(false)}
                aria-label="Close form"
              >
                <X size={20} />
              </button>
            </div>

            {formError && (
              <div className="academic-form-error">
                <AlertCircle size={17} />
                {formError}
              </div>
            )}

            <form onSubmit={handleSubmit}>
              <div className="academic-form-grid">
                {renderFormFields()}
              </div>

              <div className="academic-form-actions">
                <button
                  type="button"
                  className="academic-cancel-button"
                  onClick={() => setShowForm(false)}
                  disabled={saving}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="academic-primary-button"
                  disabled={saving}
                >
                  {saving ? 'Saving...' : editingRecord ? 'Save changes' : 'Create record'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default AcademicSetupPage;
