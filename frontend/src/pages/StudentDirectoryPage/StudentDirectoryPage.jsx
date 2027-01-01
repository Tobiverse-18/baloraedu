
import {
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';

import {
  ArrowLeft,
  Search,
  Users,
  UserRound,
  RefreshCw,
  X,
  Eye,
  Mail,
  Phone,
  Trash2,
  CalendarDays,
  GraduationCap,
  AlertCircle,
  Pencil,
} from 'lucide-react';

import { useNavigate, useParams } from 'react-router-dom';
import SchoolContext from '../../context/SchoolContext';
import schoolService from '../../services/schoolService';
import academicService from '../../services/academicService';


import './StudentDirectoryPage.css';

const initialForm = {
  admission_number: '',
  first_name: '',
  middle_name: '',
  last_name: '',
  date_of_birth: '',
  gender: '',
  email: '',
  phone_number: '',
  address: '',
  admission_date: '',
  status: 'active',
  notes: '',
};


const statusLabels = {
  active: 'Active',
  inactive: 'Inactive',
  graduated: 'Graduated',
  transferred: 'Transferred',
  withdrawn: 'Withdrawn',
};

function getStudentsArray(response) {
  const payload = response?.data ?? response;

  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.results)) return payload.results;
  if (Array.isArray(payload?.data)) return payload.data;

  return [];
}

function getErrorMessage(error) {
  const data = error.response?.data;

  if (data?.detail) return data.detail;

  if (typeof data === 'object' && data !== null) {
    const firstError = Object.values(data).flat()[0];

    if (firstError) {
      return String(firstError);
    }
  }

  if (error.response?.status === 403) {
    return 'You do not have permission to manage students in this school.';
  }

  return 'Something went wrong. Please try again.';
}

function StudentDirectoryPage() {
  const { schoolId } = useParams();
  const navigate = useNavigate();

  const { selectedRole } = useContext(SchoolContext);

  const canRemoveRecords = [
    'school_owner',
    'it_administrator',
  ].includes(selectedRole);

  const [formerStudents, setFormerStudents] = useState([]);
  const [formerStudentsLoading, setFormerStudentsLoading] = useState(false);
  const [showFormerStudents, setShowFormerStudents] = useState(false);
  const [removingStudentId, setRemovingStudentId] = useState(null);
  const [restoringStudentId, setRestoringStudentId] = useState(null);
  const [studentRelationships, setStudentRelationships] = useState([]);

  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [search, setSearch] = useState('');
  const [classFilter, setClassFilter] = useState('all');

  const [showForm, setShowForm] = useState(false);
  const [selectedStudent, setSelectedStudent] = useState(null);
  const [editingStudent, setEditingStudent] = useState(null);

  const [form, setForm] = useState(initialForm);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  // Used to populate the class filter.
  const [academicClasses, setAcademicClasses] = useState([]);

  const loadStudents = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const studentResponse = await schoolService.getStudents(schoolId);

      setStudents(getStudentsArray(studentResponse));

      try {
        const relationshipResponse =
          await schoolService.getParentGuardianRelationships(schoolId);

        setStudentRelationships(getStudentsArray(relationshipResponse));
      } catch (relationshipError) {
        console.error('Failed to load student-parent relationships:', relationshipError);
        setStudentRelationships([]);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  const loadFormerStudents = useCallback(async () => {
    if (!canRemoveRecords) return;

    try {
      setFormerStudentsLoading(true);
      setError('');

      const response = await schoolService.getFormerStudents(schoolId);

      setFormerStudents(getStudentsArray(response));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setFormerStudentsLoading(false);
    }
  }, [schoolId, canRemoveRecords]);

  const loadAcademicOptions = useCallback(async () => {
    try {
      const classResponse = await academicService.getClasses(schoolId);
      setAcademicClasses(getStudentsArray(classResponse));
    } catch (err) {
      console.error('Unable to load academic classes:', err);
    }
  }, [schoolId]);

  useEffect(() => {
    loadStudents();
    loadAcademicOptions();

    if (canRemoveRecords) {
      loadFormerStudents();
    }
  }, [
    loadStudents,
    loadAcademicOptions,
    loadFormerStudents,
    canRemoveRecords,
  ]);

  const directoryStudents = showFormerStudents
    ? formerStudents
    : students;

  const filteredStudents = useMemo(() => {
    return directoryStudents.filter((student) => {
      const query = search.trim().toLowerCase();

      const fullName = [
        student.first_name || '',
        student.middle_name || '',
        student.last_name || '',
      ].join(' ').toLowerCase();

      const matchesSearch =
        !query ||
        fullName.includes(query) ||
        (student.admission_number || '').toLowerCase().includes(query);

      const currentClass = student.current_class || 'Not assigned';

      const matchesClass =
        classFilter === 'all' ||
        (classFilter === 'unassigned'
          ? currentClass === 'Not assigned'
          : currentClass === classFilter);

      return matchesSearch && matchesClass;
    });
  }, [directoryStudents, search, classFilter]);

  const studentParents = useMemo(() => {
    const parentMap = {};

    studentRelationships.forEach((relationship) => {
      const studentId =
        typeof relationship.student === 'object'
          ? relationship.student?.id
          : relationship.student;

      if (!studentId) return;

      const guardian = relationship.guardian;

      const parentName =
        relationship.guardian_name ||
        guardian?.full_name ||
        guardian?.name ||
        (guardian
          ? `${guardian.first_name || ''} ${guardian.last_name || ''}`.trim()
          : '');

      if (!parentName) return;

      if (!parentMap[studentId]) {
        parentMap[studentId] = [];
      }

      parentMap[studentId].push({
        name: parentName,
        isPrimary: relationship.is_primary,
      });
    });

    Object.keys(parentMap).forEach((studentId) => {
      parentMap[studentId].sort(
        (a, b) => Number(b.isPrimary) - Number(a.isPrimary)
      );

      parentMap[studentId] = [
        ...new Set(parentMap[studentId].map((parent) => parent.name)),
      ];
    });

    return parentMap;
  }, [studentRelationships]);

  const activeCount = students.length;
  const formerCount = formerStudents.length;

  const handleFormChange = (event) => {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };



  const openEditStudent = (student) => {
    setEditingStudent(student);

    setForm({
      admission_number: student.admission_number || '',
      first_name: student.first_name || '',
      middle_name: student.middle_name || '',
      last_name: student.last_name || '',
      date_of_birth: student.date_of_birth?.slice(0, 10) || '',
      gender: student.gender || '',
      email: student.email || '',
      phone_number: student.phone_number || '',
      address: student.address || '',
      admission_date: student.admission_date?.slice(0, 10) || '',
      status: student.status || 'active',
      notes: student.notes || '',
    });

    setFormError('');
    setSelectedStudent(null);
    setShowForm(true);
  };

  const handleSaveStudent = async (event) => {
    event.preventDefault();

    if (!editingStudent) {
      return;
    }

    try {
      setSaving(true);
      setFormError('');
      setSuccessMessage('');

      const payload = {
        ...form,
        date_of_birth: form.date_of_birth || null,
        admission_date: form.admission_date || null,
      };

      await schoolService.updateStudent(
        schoolId,
        editingStudent.id,
        payload
      );

      setSuccessMessage('Student record updated successfully.');

      setForm(initialForm);
      setEditingStudent(null);
      setShowForm(false);

      await loadStudents();
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const openStudentDetails = async (student) => {
    try {
      setError('');

      const response = await schoolService.getStudent(
        schoolId,
        student.id
      );

      setSelectedStudent(response?.data ?? response);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleRemoveStudent = async (student) => {
    if (!canRemoveRecords || !student?.id) return;

    const studentName =
      student.full_name ||
      `${student.first_name || ''} ${student.last_name || ''}`.trim();

    const confirmed = window.confirm(
      `Remove ${studentName} from this school's active student directory?\n\n` +
      'This will revoke their access to this school. Their student profile ' +
      'and historical records will be preserved and available in Former Students.'
    );

    if (!confirmed) return;

    try {
      setRemovingStudentId(student.id);
      setError('');
      setSuccessMessage('');

      const response = await schoolService.removeStudent(
        schoolId,
        student.id
      );

      setSuccessMessage(
        response?.detail ||
        `${studentName} has been removed from the active student directory.`
      );

      setSelectedStudent(null);

      await Promise.all([
        loadStudents(),
        loadFormerStudents(),
      ]);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setRemovingStudentId(null);
    }
  };

  const handleRestoreStudent = async (student) => {
    if (!canRemoveRecords || !student?.id) return;

    const studentName =
      student.full_name ||
      `${student.first_name || ''} ${student.last_name || ''}`.trim();

    const confirmed = window.confirm(
      `Restore ${studentName} to this school's active student directory?\n\n` +
      'Their existing student profile and historical records will be preserved. ' +
      'Their student membership and access to this school will also be reactivated.'
    );

    if (!confirmed) return;

    try {
      setRestoringStudentId(student.id);
      setError('');
      setSuccessMessage('');

      const response = await schoolService.restoreStudent(
        schoolId,
        student.id
      );

      setSuccessMessage(
        response?.detail ||
        `${studentName} has been restored successfully.`
      );

      setSelectedStudent(null);

      await Promise.all([
        loadStudents(),
        loadFormerStudents(),
      ]);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setRestoringStudentId(null);
    }
  };

  const formatDate = (dateString) => {
    if (!dateString) return 'Not provided';

    const date = new Date(dateString);

    if (Number.isNaN(date.getTime())) {
      return 'Not provided';
    }

    return date.toLocaleDateString('en-NG', {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    });
  };

  return (
    <div className="student-directory">
      <header className="student-directory-header">
        <button
          className="student-back-button"
          type="button"
          onClick={() => navigate(`/schools/${schoolId}`)}
        >
          <ArrowLeft size={18} />
          Back to overview
        </button>

        <div className="student-header-main">
          <div>
            <span className="student-eyebrow">
              SCHOOL MANAGEMENT
            </span>

            <h1>Student Management</h1>

            <p>
              Manage student records and admission information.
            </p>
          </div>

        </div>
      </header>

      {successMessage && (
        <div className="student-success-message">
          {successMessage}

          <button
            type="button"
            onClick={() => setSuccessMessage('')}
          >
            <X size={16} />
          </button>
        </div>
      )}

      <section className="student-stat-grid">
        <div className="student-stat-card">
          <div className="student-stat-icon purple">
            <Users size={21} />
          </div>

          <div>
            <span>
              {canRemoveRecords ? 'Total students' : 'Active students'}
            </span>
            <strong>
              {canRemoveRecords
                ? activeCount + formerCount
                : activeCount}
            </strong>
          </div>
        </div>

        <div className="student-stat-card">
          <div className="student-stat-icon green">
            <GraduationCap size={21} />
          </div>

          <div>
            <span>Active students</span>
            <strong>{activeCount}</strong>
          </div>
        </div>

        {canRemoveRecords && (
          <div className="student-stat-card">
            <div className="student-stat-icon orange">
              <UserRound size={21} />
            </div>

            <div>
              <span>Former students</span>
              <strong>{formerCount}</strong>
            </div>
          </div>
        )}
      </section>

      <section className="student-directory-panel">
        <div className="student-panel-heading">
          <div>
            <h2>
              {showFormerStudents ? 'Former students' : 'Student directory'}
            </h2>

            <p>
              {showFormerStudents
                ? 'View removed student profiles and their preserved records.'
                : 'View and manage students registered in this school.'}
            </p>
          </div>

          <button
            className="student-refresh-button"
            type="button"
            onClick={showFormerStudents ? loadFormerStudents : loadStudents}
            disabled={showFormerStudents ? formerStudentsLoading : loading}
            title="Refresh students"
          >
            <RefreshCw size={17} />
          </button>
        </div>

        {canRemoveRecords && (
          <div className="student-directory-tabs">
            <button
              type="button"
              className={!showFormerStudents ? 'active' : ''}
              onClick={() => {
                setShowFormerStudents(false);
                setSearch('');
                setClassFilter('all');
                setError('');
              }}
            >
              Active Students
            </button>

            <button
              type="button"
              className={showFormerStudents ? 'active' : ''}
              onClick={() => {
                setShowFormerStudents(true);
                setSearch('');
                setClassFilter('all');
                setError('');
                loadFormerStudents();
              }}
            >
              Former Students
            </button>
          </div>
        )}

        <div className="student-toolbar">
          <div className="student-search">
            <Search size={18} />

            <input
              type="search"
              placeholder={
                showFormerStudents
                  ? 'Search former students...'
                  : 'Search name or admission number...'
              }
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <select
            value={classFilter}
            onChange={(event) => setClassFilter(event.target.value)}
            aria-label="Filter by class"
          >
            <option value="all">All classes</option>

            {academicClasses.map((schoolClass) => (
              <option
                key={schoolClass.id}
                value={schoolClass.full_name}
              >
                {schoolClass.full_name}
              </option>
            ))}

            <option value="unassigned">Not assigned</option>
          </select>
        </div>

        {error && (
          <div className="student-error">
            <AlertCircle size={19} />
            <span>{error}</span>

            <button
              type="button"
              onClick={showFormerStudents ? loadFormerStudents : loadStudents}
            >
              Try again
            </button>
          </div>
        )}

        {(showFormerStudents ? formerStudentsLoading : loading) ? (
          <div className="student-loading">
            <RefreshCw size={25} className="student-spinner" />
            <p>
              {showFormerStudents
                ? 'Loading former student records...'
                : 'Loading student records...'}
            </p>
          </div>
        ) : !error && filteredStudents.length === 0 ? (
          <div className="student-empty">
            <div className="student-empty-icon">
              <GraduationCap size={30} />
            </div>

            <h3>
              {directoryStudents.length === 0
                ? (showFormerStudents
                    ? 'No former students'
                    : 'No students registered yet')
                : 'No matching students'}
            </h3>

            <p>
              {directoryStudents.length === 0
                ? (showFormerStudents
                    ? 'Students removed from this school will appear here.'
                    : "Students will appear here after they register through your school's public page or accept a school invitation.")
                : 'Try changing your search or class filter.'}
            </p>

          </div>
        ) : !error && (
          <>
            <div className="student-table-wrapper">
              <table className="student-table">
                <thead>
                  <tr>
                    <th>Student</th>
                    <th>Admission number</th>
                    <th>Class</th>
                    <th>Gender</th>
                    <th>Parent</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredStudents.map((student) => (
                    <tr key={student.id}>
                      <td>
                        <div className="student-name-cell">
                          <div className="student-avatar">
                            {(student.first_name || 'S')
                              .charAt(0)
                              .toUpperCase()}
                          </div>

                          <div>
                            <strong>
                              {student.full_name ||
                                `${student.first_name || ''} ${student.last_name || ''}`}
                            </strong>

                            <span>
                              {student.email || 'No email provided'}
                            </span>
                          </div>
                        </div>
                      </td>

                      <td>{student.admission_number}</td>

                      <td>{student.current_class || 'Not assigned'}</td>

                      <td>
                        {student.gender
                          ? student.gender.charAt(0).toUpperCase() +
                            student.gender.slice(1)
                          : '—'}
                      </td>

                      <td>
                        <div className="student-parent-cell">
                          {studentParents[student.id]?.length ? (
                            studentParents[student.id].map((parentName, index) => (
                              <span key={`${student.id}-${index}`}>
                                {parentName}
                              </span>
                            ))
                          ) : (
                            <span className="student-no-parent">Not linked</span>
                          )}
                        </div>
                      </td>

                      <td>
                        <span
                          className={`student-status student-status-${student.status}`}
                        >
                          {statusLabels[student.status] || student.status}
                        </span>
                      </td>

                      <td>
                        <div className="student-row-actions">
                          <button
                            type="button"
                            className="student-view-button"
                            onClick={() => openStudentDetails(student)}
                          >
                            <Eye size={16} />
                            View
                          </button>

                          {canRemoveRecords && !showFormerStudents && (
                            <button
                              type="button"
                              className="student-remove-button"
                              onClick={() => handleRemoveStudent(student)}
                              disabled={removingStudentId === student.id}
                            >
                              <Trash2 size={15} />
                              {removingStudentId === student.id ? 'Removing...' : 'Remove'}
                            </button>
                          )}

                          {canRemoveRecords && showFormerStudents && (
                            <button
                              type="button"
                              className="student-restore-button"
                              onClick={() => handleRestoreStudent(student)}
                              disabled={restoringStudentId === student.id}
                            >
                              <RefreshCw size={15} />
                              {restoringStudentId === student.id ? 'Restoring...' : 'Restore'}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="student-table-footer">
              Showing {filteredStudents.length} of {directoryStudents.length} students
            </div>
          </>
        )}
      </section>

      {showForm && editingStudent && (
        <div
          className="student-modal-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !saving) {
              setShowForm(false);
              setEditingStudent(null);
            }
          }}
        >
          <div className="student-modal">
            <div className="student-modal-heading">
              <div>
                <span>STUDENT ADMISSION</span>

                <h2>Edit student</h2>

                <p>Update the student information below.</p>
              </div>

              <button
                type="button"
                onClick={() => {
                  if (!saving) {
                    setShowForm(false);
                    setEditingStudent(null);
                  }
                }}
                aria-label="Close form"
              >
                <X size={21} />
              </button>
            </div>

            {formError && (
              <div className="student-form-error">
                <AlertCircle size={17} />
                {formError}
              </div>
            )}

            <form onSubmit={handleSaveStudent}>
              <div className="student-form-grid">
                <label>
                  Admission number *
                  <input
                    name="admission_number"
                    value={form.admission_number}
                    onChange={handleFormChange}
                    required
                  />
                </label>

                <label>
                  First name *
                  <input
                    name="first_name"
                    value={form.first_name}
                    onChange={handleFormChange}
                    required
                  />
                </label>

                <label>
                  Middle name
                  <input
                    name="middle_name"
                    value={form.middle_name}
                    onChange={handleFormChange}
                  />
                </label>

                <label>
                  Last name *
                  <input
                    name="last_name"
                    value={form.last_name}
                    onChange={handleFormChange}
                    required
                  />
                </label>

                <label>
                  Date of birth
                  <input
                    type="date"
                    name="date_of_birth"
                    value={form.date_of_birth}
                    onChange={handleFormChange}
                  />
                </label>

                <label>
                  Gender
                  <select
                    name="gender"
                    value={form.gender}
                    onChange={handleFormChange}
                  >
                    <option value="">Select gender</option>
                    <option value="male">Male</option>
                    <option value="female">Female</option>
                    <option value="other">Other</option>
                  </select>
                </label>

                <label>
                  Email address
                  <input
                    type="email"
                    name="email"
                    value={form.email}
                    onChange={handleFormChange}
                  />
                </label>

                <label>
                  Phone number
                  <input
                    name="phone_number"
                    value={form.phone_number}
                    onChange={handleFormChange}
                  />
                </label>

                <label>
                  Admission date
                  <input
                    type="date"
                    name="admission_date"
                    value={form.admission_date}
                    onChange={handleFormChange}
                  />
                </label>

                <label>
                  Student status
                  <select
                    name="status"
                    value={form.status}
                    onChange={handleFormChange}
                  >
                    <option value="active">Active</option>
                    <option value="inactive">Inactive</option>
                    <option value="graduated">Graduated</option>
                    <option value="transferred">Transferred</option>
                    <option value="withdrawn">Withdrawn</option>
                  </select>
                </label>

                <label className="student-form-full">
                  Residential address
                  <textarea
                    name="address"
                    rows="2"
                    value={form.address}
                    onChange={handleFormChange}
                  />
                </label>

                <label className="student-form-full">
                  Additional notes
                  <textarea
                    name="notes"
                    rows="3"
                    value={form.notes}
                    onChange={handleFormChange}
                  />
                </label>

              </div>

              <div className="student-form-actions">
                <button
                  type="button"
                  className="student-cancel-button"
                  onClick={() => {
                    if (!saving) {
                      setShowForm(false);
                      setEditingStudent(null);
                      setForm(initialForm);
                    }
                  }}
                  disabled={saving}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="student-add-button"
                  disabled={saving}
                >
                  {saving ? 'Saving...' : 'Save changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {selectedStudent && (
        <div
          className="student-modal-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setSelectedStudent(null);
            }
          }}
        >
          <div className="student-details-modal">
            <div className="student-modal-heading">
              <div>
                <span>STUDENT RECORD</span>
                <h2>Student details</h2>
              </div>

              <button
                type="button"
                onClick={() => setSelectedStudent(null)}
                aria-label="Close student details"
              >
                <X size={21} />
              </button>
            </div>

            <div className="student-details-profile">
              <div className="student-details-avatar">
                {(selectedStudent.first_name || 'S')
                  .charAt(0)
                  .toUpperCase()}
              </div>

              <div>
                <h3>
                  {selectedStudent.full_name ||
                    `${selectedStudent.first_name || ''} ${selectedStudent.last_name || ''}`}
                </h3>

                <span>{selectedStudent.admission_number}</span>
              </div>
            </div>

            <div className="student-details-actions">
              {selectedStudent.status === 'active' && (
                <>
                  <button
                    type="button"
                    className="student-add-button"
                    onClick={() => openEditStudent(selectedStudent)}
                  >
                    <Pencil size={17} />
                    Edit student
                  </button>

                  {canRemoveRecords && (
                    <button
                      type="button"
                      className="student-remove-button"
                      onClick={() => handleRemoveStudent(selectedStudent)}
                      disabled={removingStudentId === selectedStudent.id}
                    >
                      <Trash2 size={16} />
                      {removingStudentId === selectedStudent.id
                        ? 'Removing...'
                        : 'Remove student'}
                    </button>
                  )}
                </>
              )}

              {selectedStudent.status === 'inactive' && (
                <>
                  <span className="student-former-label">
                    Former student · Historical profile preserved
                  </span>

                  {canRemoveRecords && (
                    <button
                      type="button"
                      className="student-restore-button"
                      onClick={() => handleRestoreStudent(selectedStudent)}
                      disabled={restoringStudentId === selectedStudent.id}
                    >
                      <RefreshCw size={16} />
                      {restoringStudentId === selectedStudent.id
                        ? 'Restoring...'
                        : 'Restore student'}
                    </button>
                  )}
                </>
              )}
            </div>

            <div className="student-details-grid">
              <div>
                <span>Gender</span>
                <strong>{selectedStudent.gender || 'Not provided'}</strong>
              </div>

              <div>
                <span>Date of birth</span>
                <strong>
                  {formatDate(selectedStudent.date_of_birth)}
                </strong>
              </div>

              <div>
                <span>Email address</span>
                <strong>
                  <Mail size={15} />
                  {selectedStudent.email || 'Not provided'}
                </strong>
              </div>

              <div>
                <span>Phone number</span>
                <strong>
                  <Phone size={15} />
                  {selectedStudent.phone_number || 'Not provided'}
                </strong>
              </div>

              <div>
                <span>Admission date</span>
                <strong>
                  <CalendarDays size={15} />
                  {formatDate(selectedStudent.admission_date)}
                </strong>
              </div>

              <div>
                <span>Status</span>
                <strong>
                  {statusLabels[selectedStudent.status] ||
                    selectedStudent.status}
                </strong>
              </div>

              <div className="student-details-full">
                <span>Address</span>
                <strong>
                  {selectedStudent.address || 'Not provided'}
                </strong>
              </div>

              <div className="student-details-full">
                <span>Notes</span>
                <strong>
                  {selectedStudent.notes || 'No additional notes'}
                </strong>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default StudentDirectoryPage;
