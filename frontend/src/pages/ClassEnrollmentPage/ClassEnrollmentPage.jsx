
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  ClipboardList,
  GraduationCap,
  Plus,
  RefreshCw,
  Search,
  X,
  AlertCircle,
  Users,
  Pencil,
} from 'lucide-react';
import { useNavigate, useParams } from 'react-router-dom';

import schoolService from '../../services/schoolService';
import enrollmentService from '../../services/enrollmentService';

import './ClassEnrollmentPage.css';

const initialForm = {
  student: '',
  session: '',
  school_class: '',
  enrollment_date: new Date().toISOString().slice(0, 10),
  status: 'active',
  remarks: '',
};

const statusLabels = {
  active: 'Active',
  completed: 'Completed',
  promoted: 'Promoted',
  transferred: 'Transferred',
  withdrawn: 'Withdrawn',
};

function getArray(response) {
  const payload = response?.data ?? response;

  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.results)) return payload.results;
  if (Array.isArray(payload?.data)) return payload.data;

  return [];
}

function getRelatedId(value) {
  if (!value) return '';
  return typeof value === 'object' ? value.id || '' : value;
}

function getErrorMessage(error) {
  const data = error.response?.data;

  if (data?.detail) return data.detail;

  if (data && typeof data === 'object') {
    const firstError = Object.values(data).flat()[0];
    if (firstError) return String(firstError);
  }

  if (error.response?.status === 403) {
    return 'You do not have permission to manage student enrollments.';
  }

  return 'Something went wrong. Please try again.';
}

function ClassEnrollmentPage() {
  const { schoolId } = useParams();
  const navigate = useNavigate();

  const [enrollments, setEnrollments] = useState([]);
  const [students, setStudents] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [classes, setClasses] = useState([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [search, setSearch] = useState('');
  const [sessionFilter, setSessionFilter] = useState('all');
  const [classFilter, setClassFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  const [showForm, setShowForm] = useState(false);
  const [editingEnrollmentId, setEditingEnrollmentId] = useState(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');
  const [form, setForm] = useState(initialForm);

  const isEditing = Boolean(editingEnrollmentId);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const [
        enrollmentResponse,
        studentResponse,
        sessionResponse,
        classResponse,
      ] = await Promise.all([
        enrollmentService.getEnrollments(schoolId),
        schoolService.getStudents(schoolId),
        enrollmentService.getSessions(schoolId),
        enrollmentService.getClasses(schoolId),
      ]);

      setEnrollments(getArray(enrollmentResponse));
      setStudents(getArray(studentResponse));
      setSessions(getArray(sessionResponse));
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

  const filteredEnrollments = useMemo(() => {
    return enrollments.filter((enrollment) => {
      const query = search.trim().toLowerCase();

      const studentName = (
        enrollment.student_name || ''
      ).toLowerCase();

      const admissionNumber = (
        enrollment.student?.admission_number || ''
      ).toLowerCase();

      const matchesSearch =
        !query ||
        studentName.includes(query) ||
        admissionNumber.includes(query);

      const matchesSession =
        sessionFilter === 'all' ||
        String(enrollment.session) === sessionFilter;

      const matchesClass =
        classFilter === 'all' ||
        String(enrollment.school_class) === classFilter;

      const matchesStatus =
        statusFilter === 'all' ||
        enrollment.status === statusFilter;

      return (
        matchesSearch &&
        matchesSession &&
        matchesClass &&
        matchesStatus
      );
    });
  }, [
    enrollments,
    search,
    sessionFilter,
    classFilter,
    statusFilter,
  ]);

  const activeCount = enrollments.filter(
    (item) => item.status === 'active'
  ).length;

  const completedCount = enrollments.filter(
    (item) => item.status === 'completed'
  ).length;

  const openCreateForm = () => {
    setEditingEnrollmentId(null);

    setForm({
      ...initialForm,
      session: sessions.find((session) => session.is_current)?.id || '',
    });

    setFormError('');
    setSuccess('');
    setShowForm(true);
  };

  const openEditForm = (enrollment) => {
    setEditingEnrollmentId(enrollment.id);

    setForm({
      student: getRelatedId(enrollment.student),
      session: getRelatedId(enrollment.session),
      school_class: getRelatedId(enrollment.school_class),
      enrollment_date: enrollment.enrollment_date || '',
      status: enrollment.status || 'active',
      remarks: enrollment.remarks || '',
    });

    setFormError('');
    setSuccess('');
    setShowForm(true);
  };

  const closeForm = () => {
    if (saving) return;

    setShowForm(false);
    setEditingEnrollmentId(null);
    setFormError('');
    setForm(initialForm);
  };

  const handleFormChange = (event) => {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const handleFormSubmit = async (event) => {
    event.preventDefault();

    try {
      setSaving(true);
      setFormError('');
      setSuccess('');

      const payload = {
        ...form,
        student: form.student,
        session: form.session,
        school_class: form.school_class,
      };

      if (isEditing) {
        await enrollmentService.updateEnrollment(
          schoolId,
          editingEnrollmentId,
          payload
        );

        setSuccess('Enrollment updated successfully.');
      } else {
        await enrollmentService.createEnrollment(
          schoolId,
          payload
        );

        setSuccess('Student enrolled successfully.');
      }

      setShowForm(false);
      setEditingEnrollmentId(null);
      setForm(initialForm);

      await loadData();
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleStatusChange = async (enrollment, newStatus) => {
    if (newStatus === enrollment.status) return;

    try {
      setError('');
      setSuccess('');

      await enrollmentService.updateEnrollment(
        schoolId,
        enrollment.id,
        { status: newStatus }
      );

      setSuccess(
        `Enrollment status changed to ${statusLabels[newStatus]}.`
      );

      await loadData();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const formatDate = (dateString) => {
    if (!dateString) return '—';

    const date = new Date(dateString);

    if (Number.isNaN(date.getTime())) return '—';

    return date.toLocaleDateString('en-NG', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  };

  return (
    <div className="enrollment-page">
      <header className="enrollment-header">
        <button
          type="button"
          className="enrollment-back-button"
          onClick={() => navigate(`/schools/${schoolId}`)}
        >
          <ArrowLeft size={18} />
          Back to overview
        </button>

        <div className="enrollment-heading-row">
          <div>
            <span className="enrollment-eyebrow">
              SCHOOL MANAGEMENT
            </span>

            <h1>Class Enrollment</h1>

            <p>
              Place registered students into academic sessions and classes.
            </p>
          </div>

          <button
            type="button"
            className="enrollment-primary-button"
            onClick={openCreateForm}
            disabled={!students.length || !sessions.length || !classes.length}
          >
            <Plus size={18} />
            New enrollment
          </button>
        </div>
      </header>

      {success && (
        <div className="enrollment-success">
          <CheckCircle2 size={18} />
          <span>{success}</span>
          <button type="button" onClick={() => setSuccess('')}>
            <X size={16} />
          </button>
        </div>
      )}

      <section className="enrollment-stats">
        <div className="enrollment-stat-card">
          <div className="enrollment-stat-icon purple">
            <ClipboardList size={21} />
          </div>
          <div>
            <span>Total enrollments</span>
            <strong>{enrollments.length}</strong>
          </div>
        </div>

        <div className="enrollment-stat-card">
          <div className="enrollment-stat-icon green">
            <Users size={21} />
          </div>
          <div>
            <span>Active enrollments</span>
            <strong>{activeCount}</strong>
          </div>
        </div>

        <div className="enrollment-stat-card">
          <div className="enrollment-stat-icon orange">
            <GraduationCap size={21} />
          </div>
          <div>
            <span>Completed enrollments</span>
            <strong>{completedCount}</strong>
          </div>
        </div>
      </section>

      <section className="enrollment-panel">
        <div className="enrollment-panel-heading">
          <div>
            <h2>Enrollment records</h2>
            <p>
              Manage class placements and student academic progression.
            </p>
          </div>

          <button
            type="button"
            className="enrollment-refresh-button"
            onClick={loadData}
            disabled={loading}
            title="Refresh enrollments"
          >
            <RefreshCw size={17} />
          </button>
        </div>

        <div className="enrollment-toolbar">
          <div className="enrollment-search">
            <Search size={18} />
            <input
              type="search"
              placeholder="Search student name..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <select
            value={sessionFilter}
            onChange={(event) => setSessionFilter(event.target.value)}
            aria-label="Filter by academic session"
          >
            <option value="all">All sessions</option>
            {sessions.map((session) => (
              <option key={session.id} value={session.id}>
                {session.name}
              </option>
            ))}
          </select>

          <select
            value={classFilter}
            onChange={(event) => setClassFilter(event.target.value)}
            aria-label="Filter by class"
          >
            <option value="all">All classes</option>
            {classes.map((schoolClass) => (
              <option key={schoolClass.id} value={schoolClass.id}>
                {schoolClass.full_name || schoolClass.class_level_name}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
            aria-label="Filter by enrollment status"
          >
            <option value="all">All statuses</option>
            {Object.entries(statusLabels).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>

        {error && (
          <div className="enrollment-error">
            <AlertCircle size={18} />
            <span>{error}</span>
            <button type="button" onClick={loadData}>
              Try again
            </button>
          </div>
        )}

        {loading ? (
          <div className="enrollment-empty-state">
            <RefreshCw size={25} className="enrollment-spinner" />
            <p>Loading enrollment records...</p>
          </div>
        ) : !error && filteredEnrollments.length === 0 ? (
          <div className="enrollment-empty-state">
            <div className="enrollment-empty-icon">
              <BookOpen size={29} />
            </div>
            <h3>
              {enrollments.length
                ? 'No matching enrollments'
                : 'No class enrollments yet'}
            </h3>
            <p>
              {enrollments.length
                ? 'Try adjusting your search or filters.'
                : 'Enroll an existing student into an academic session and class.'}
            </p>
            {!enrollments.length && (
              <button
                type="button"
                className="enrollment-primary-button"
                onClick={openCreateForm}
                disabled={!students.length || !sessions.length || !classes.length}
              >
                <Plus size={18} />
                Create first enrollment
              </button>
            )}
          </div>
        ) : !error && (
          <>
            <div className="enrollment-table-wrapper">
              <table className="enrollment-table">
                <thead>
                  <tr>
                    <th>Student</th>
                    <th>Academic session</th>
                    <th>Class</th>
                    <th>Enrollment date</th>
                    <th>Status</th>
                    <th>Update status</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredEnrollments.map((enrollment) => (
                    <tr key={enrollment.id}>
                      <td>
                        <div className="enrollment-student-cell">
                          <div className="enrollment-student-avatar">
                            {(enrollment.student_name || 'S')
                              .charAt(0)
                              .toUpperCase()}
                          </div>
                          <strong>
                            {enrollment.student_name || 'Student'}
                          </strong>
                        </div>
                      </td>

                      <td>
                        {enrollment.session_name || '—'}
                      </td>

                      <td>
                        {enrollment.class_name || '—'}
                      </td>

                      <td>
                        {formatDate(enrollment.enrollment_date)}
                      </td>

                      <td>
                        <span
                          className={`enrollment-status enrollment-status-${enrollment.status}`}
                        >
                          {statusLabels[enrollment.status] ||
                            enrollment.status}
                        </span>
                      </td>

                      <td>
                        <select
                          className="enrollment-status-select"
                          value={enrollment.status}
                          onChange={(event) =>
                            handleStatusChange(
                              enrollment,
                              event.target.value
                            )
                          }
                          aria-label={`Update status for ${enrollment.student_name}`}
                        >
                          {Object.entries(statusLabels).map(
                            ([value, label]) => (
                              <option key={value} value={value}>
                                {label}
                              </option>
                            )
                          )}
                        </select>
                      </td>

                      <td>
                        <button
                          type="button"
                          className="enrollment-edit-button"
                          onClick={() => openEditForm(enrollment)}
                          title={`Edit enrollment for ${enrollment.student_name || 'student'}`}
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

            <div className="enrollment-table-footer">
              Showing {filteredEnrollments.length} of {enrollments.length} enrollments
            </div>
          </>
        )}
      </section>

      {showForm && (
        <div
          className="enrollment-modal-overlay"
          onMouseDown={(event) => {
            if (
              event.target === event.currentTarget &&
              !saving
            ) {
              closeForm();
            }
          }}
        >
          <div className="enrollment-modal">
            <div className="enrollment-modal-heading">
              <div>
                <span>ACADEMIC RECORDS</span>
                <h2>
                  {isEditing
                    ? 'Edit student enrollment'
                    : 'Enrol student into a class'}
                </h2>
                <p>
                  {isEditing
                    ? "Correct the student's academic placement or enrollment details."
                    : 'Select a student and assign their academic placement.'}
                </p>
              </div>

              <button
                type="button"
                onClick={closeForm}
                disabled={saving}
                aria-label="Close enrollment form"
              >
                <X size={20} />
              </button>
            </div>

            {formError && (
              <div className="enrollment-form-error">
                <AlertCircle size={17} />
                {formError}
              </div>
            )}

            <form onSubmit={handleFormSubmit}>
              <div className="enrollment-form-grid">
                <label>
                  Student *
                  <select
                    name="student"
                    value={form.student}
                    onChange={handleFormChange}
                    required
                  >
                    <option value="">Select a student</option>
                    {students.map((student) => (
                      <option key={student.id} value={student.id}>
                        {student.full_name ||
                          `${student.first_name || ''} ${student.last_name || ''}`}
                        {' — '}
                        {student.admission_number}
                      </option>
                    ))}
                  </select>
                </label>

                <label>
                  Academic session *
                  <select
                    name="session"
                    value={form.session}
                    onChange={handleFormChange}
                    required
                  >
                    <option value="">Select session</option>
                    {sessions.map((session) => (
                      <option key={session.id} value={session.id}>
                        {session.name}
                        {session.is_current ? ' (Current)' : ''}
                      </option>
                    ))}
                  </select>
                </label>

                <label>
                  Class *
                  <select
                    name="school_class"
                    value={form.school_class}
                    onChange={handleFormChange}
                    required
                  >
                    <option value="">Select class</option>
                    {classes
                      .filter(
                        (item) =>
                          item.is_active ||
                          String(item.id) === String(form.school_class)
                      )
                      .map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.full_name || item.class_level_name}
                        </option>
                      ))}
                  </select>
                </label>

                <label>
                  Enrollment date *
                  <input
                    type="date"
                    name="enrollment_date"
                    value={form.enrollment_date}
                    onChange={handleFormChange}
                    required
                  />
                </label>

                <label>
                  Enrollment status
                  <select
                    name="status"
                    value={form.status}
                    onChange={handleFormChange}
                  >
                    {Object.entries(statusLabels).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="enrollment-form-full">
                  Remarks
                  <textarea
                    name="remarks"
                    rows="3"
                    value={form.remarks}
                    onChange={handleFormChange}
                    placeholder="Optional notes about this enrollment..."
                  />
                </label>
              </div>

              <div className="enrollment-form-actions">
                <button
                  type="button"
                  className="enrollment-cancel-button"
                  onClick={closeForm}
                  disabled={saving}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="enrollment-primary-button"
                  disabled={saving}
                >
                  {saving
                    ? 'Saving...'
                    : isEditing
                      ? 'Save changes'
                      : 'Create enrollment'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default ClassEnrollmentPage;
