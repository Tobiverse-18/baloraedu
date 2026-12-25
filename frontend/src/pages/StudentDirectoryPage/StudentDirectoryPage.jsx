
import { useCallback, useEffect, useMemo, useState } from 'react';

import {
  ArrowLeft,
  Search,
  Plus,
  Users,
  UserRound,
  RefreshCw,
  X,
  Eye,
  Mail,
  Phone,
  CalendarDays,
  GraduationCap,
  AlertCircle,
  Pencil,
} from 'lucide-react';

import { useNavigate, useParams } from 'react-router-dom';
import schoolService from '../../services/schoolService';
import academicService from '../../services/academicService';
import enrollmentService from '../../services/enrollmentService';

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

const initialAssignmentForm = {
  session: '',
  school_class: '',
  enrollment_date: new Date().toISOString().slice(0, 10),
  remarks: '',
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

  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  const [showForm, setShowForm] = useState(false);
  const [selectedStudent, setSelectedStudent] = useState(null);
  const [editingStudent, setEditingStudent] = useState(null);

  const [form, setForm] = useState(initialForm);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  // Academic options for immediate class assignment.
  const [academicSessions, setAcademicSessions] = useState([]);
  const [academicClasses, setAcademicClasses] = useState([]);
  const [loadingAcademicOptions, setLoadingAcademicOptions] = useState(false);

  const [assignToClass, setAssignToClass] = useState(false);

  const [assignmentForm, setAssignmentForm] = useState(
    initialAssignmentForm
  );

  // Keeps track of a student already created when enrollment fails.
  // This prevents duplicate student registration when retrying.
  const [pendingEnrollmentStudentId, setPendingEnrollmentStudentId] =
    useState(null);

  const loadStudents = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const response = await schoolService.getStudents(schoolId);

      setStudents(getStudentsArray(response));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  const loadAcademicOptions = useCallback(async () => {
    try {
      setLoadingAcademicOptions(true);
      setFormError('');

      const [sessionResponse, classResponse] = await Promise.all([
        academicService.getSessions(schoolId),
        academicService.getClasses(schoolId),
      ]);

      const sessions = getStudentsArray(sessionResponse);
      const classes = getStudentsArray(classResponse);

      setAcademicSessions(sessions);
      setAcademicClasses(classes);

      setAssignmentForm((previous) => ({
        ...previous,
        session:
          previous.session ||
          sessions.find((session) => session.is_current)?.id ||
          '',
      }));
    } catch (err) {
      setFormError(
        `Unable to load academic sessions and classes. ${getErrorMessage(err)}`
      );
    } finally {
      setLoadingAcademicOptions(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadStudents();
  }, [loadStudents]);

  const filteredStudents = useMemo(() => {
    return students.filter((student) => {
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

      const matchesStatus =
        statusFilter === 'all' || student.status === statusFilter;

      return matchesSearch && matchesStatus;
    });
  }, [students, search, statusFilter]);

  const activeCount = students.filter(
    (student) => student.status === 'active'
  ).length;

  const inactiveCount = students.filter(
    (student) => student.status === 'inactive'
  ).length;

  const handleFormChange = (event) => {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const handleAssignmentChange = (event) => {
    const { name, value } = event.target;

    setAssignmentForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const openCreateForm = () => {
    setEditingStudent(null);
    setPendingEnrollmentStudentId(null);
    setAssignToClass(false);

    setForm(initialForm);
    setAssignmentForm({
      ...initialAssignmentForm,
      enrollment_date: new Date().toISOString().slice(0, 10),
    });

    setFormError('');
    setSuccessMessage('');
    setShowForm(true);

    loadAcademicOptions();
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

    try {
      setSaving(true);
      setFormError('');
      setSuccessMessage('');

      const payload = {
        ...form,
        date_of_birth: form.date_of_birth || null,
        admission_date: form.admission_date || null,
      };

      // Existing student editing remains unchanged.
      if (editingStudent) {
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
        return;
      }

      // Validate class assignment before registering the student.
      if (assignToClass && !pendingEnrollmentStudentId) {
        if (!assignmentForm.session || !assignmentForm.school_class) {
          setFormError(
            'Please select an academic session and class, or turn off immediate class assignment.'
          );
          return;
        }

        if (!assignmentForm.enrollment_date) {
          setFormError('Please select an enrollment date.');
          return;
        }
      }

      let studentId = pendingEnrollmentStudentId;

      // Create the student only once.
      if (!studentId) {
        const studentResponse = await schoolService.createStudent(
          schoolId,
          payload
        );

        const createdStudent = studentResponse?.data ?? studentResponse;
        studentId = createdStudent?.id;

        if (!studentId) {
          setShowForm(false);

          setSuccessMessage(
            'Student registration was submitted, but the student ID could not be retrieved. Please check the student directory before trying again.'
          );

          await loadStudents();
          return;
        }
      }

      // Assign the newly registered student to the selected class.
      if (assignToClass) {
        try {
          await enrollmentService.createEnrollment(schoolId, {
            student: studentId,
            session: assignmentForm.session,
            school_class: assignmentForm.school_class,
            enrollment_date: assignmentForm.enrollment_date,
            status: 'active',
            remarks: assignmentForm.remarks,
          });

          setSuccessMessage(
            'Student registered and successfully assigned to a class.'
          );

          setPendingEnrollmentStudentId(null);
        } catch (enrollmentError) {
          // Save the student ID so retrying won't create another student.
          setPendingEnrollmentStudentId(studentId);

          setFormError(
            `The student has been registered, but class assignment failed. ${getErrorMessage(enrollmentError)} You can correct the assignment details and try again without registering the student again.`
          );

          await loadStudents();
          return;
        }
      } else {
        setSuccessMessage('Student registered successfully.');
        setPendingEnrollmentStudentId(null);
      }

      setForm(initialForm);
      setEditingStudent(null);
      setShowForm(false);
      setAssignToClass(false);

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

          <button
            className="student-add-button"
            type="button"
            onClick={openCreateForm}
          >
            <Plus size={19} />
            Add student
          </button>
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
            <span>Total students</span>
            <strong>{students.length}</strong>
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

        <div className="student-stat-card">
          <div className="student-stat-icon orange">
            <UserRound size={21} />
          </div>

          <div>
            <span>Inactive students</span>
            <strong>{inactiveCount}</strong>
          </div>
        </div>
      </section>

      <section className="student-directory-panel">
        <div className="student-panel-heading">
          <div>
            <h2>Student directory</h2>

            <p>
              View and manage students registered in this school.
            </p>
          </div>

          <button
            className="student-refresh-button"
            type="button"
            onClick={loadStudents}
            disabled={loading}
            title="Refresh students"
          >
            <RefreshCw size={17} />
          </button>
        </div>

        <div className="student-toolbar">
          <div className="student-search">
            <Search size={18} />

            <input
              type="search"
              placeholder="Search name or admission number..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <select
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
            aria-label="Filter by student status"
          >
            <option value="all">All statuses</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
            <option value="graduated">Graduated</option>
            <option value="transferred">Transferred</option>
            <option value="withdrawn">Withdrawn</option>
          </select>
        </div>

        {error && (
          <div className="student-error">
            <AlertCircle size={19} />
            <span>{error}</span>

            <button type="button" onClick={loadStudents}>
              Try again
            </button>
          </div>
        )}

        {loading ? (
          <div className="student-loading">
            <RefreshCw size={25} className="student-spinner" />
            <p>Loading student records...</p>
          </div>
        ) : !error && filteredStudents.length === 0 ? (
          <div className="student-empty">
            <div className="student-empty-icon">
              <GraduationCap size={30} />
            </div>

            <h3>
              {students.length === 0
                ? 'No students registered yet'
                : 'No matching students'}
            </h3>

            <p>
              {students.length === 0
                ? 'Start building your student records by registering your first student.'
                : 'Try changing your search or status filter.'}
            </p>

            {students.length === 0 && (
              <button
                className="student-add-button"
                type="button"
                onClick={openCreateForm}
              >
                <Plus size={18} />
                Register first student
              </button>
            )}
          </div>
        ) : !error && (
          <>
            <div className="student-table-wrapper">
              <table className="student-table">
                <thead>
                  <tr>
                    <th>Student</th>
                    <th>Admission number</th>
                    <th>Gender</th>
                    <th>Phone number</th>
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

                      <td>
                        {student.gender
                          ? student.gender.charAt(0).toUpperCase() +
                            student.gender.slice(1)
                          : '—'}
                      </td>

                      <td>{student.phone_number || '—'}</td>

                      <td>
                        <span
                          className={`student-status student-status-${student.status}`}
                        >
                          {statusLabels[student.status] || student.status}
                        </span>
                      </td>

                      <td>
                        <button
                          type="button"
                          className="student-view-button"
                          onClick={() => openStudentDetails(student)}
                        >
                          <Eye size={16} />
                          View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="student-table-footer">
              Showing {filteredStudents.length} of {students.length} students
            </div>
          </>
        )}
      </section>

      {showForm && (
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

                <h2>
                  {editingStudent ? 'Edit student' : 'Register a student'}
                </h2>

                <p>
                  {editingStudent
                    ? 'Update the student information below.'
                    : "Enter the student's information below."}
                </p>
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

                {/* Immediate class assignment */}
                {!editingStudent && (
                  <div className="student-form-full student-assignment-section">
                    <div className="student-assignment-toggle">
                      <label>
                        <input
                          type="checkbox"
                          checked={assignToClass}
                          onChange={(event) =>
                            setAssignToClass(event.target.checked)
                          }
                          disabled={Boolean(pendingEnrollmentStudentId)}
                        />

                        <span>
                          <strong>
                            Assign student to a class now
                          </strong>

                          <small>
                            Skip the separate class enrollment process.
                          </small>
                        </span>
                      </label>
                    </div>

                    {assignToClass && (
                      <div className="student-assignment-fields">
                        {loadingAcademicOptions ? (
                          <p>
                            Loading academic sessions and classes...
                          </p>
                        ) : (
                          <>
                            <label>
                              Academic session *
                              <select
                                name="session"
                                value={assignmentForm.session}
                                onChange={handleAssignmentChange}
                                required
                              >
                                <option value="">
                                  Select academic session
                                </option>

                                {academicSessions.map((session) => (
                                  <option
                                    key={session.id}
                                    value={session.id}
                                  >
                                    {session.name}
                                    {session.is_current
                                      ? ' (Current)'
                                      : ''}
                                  </option>
                                ))}
                              </select>
                            </label>

                            <label>
                              Class *
                              <select
                                name="school_class"
                                value={assignmentForm.school_class}
                                onChange={handleAssignmentChange}
                                required
                              >
                                <option value="">Select class</option>

                                {academicClasses
                                  .filter(
                                    (schoolClass) =>
                                      schoolClass.is_active ||
                                      String(schoolClass.id) ===
                                        String(assignmentForm.school_class)
                                  )
                                  .map((schoolClass) => (
                                    <option
                                      key={schoolClass.id}
                                      value={schoolClass.id}
                                    >
                                      {schoolClass.full_name ||
                                        schoolClass.class_level_name}
                                    </option>
                                  ))}
                              </select>
                            </label>

                            <label>
                              Enrollment date *
                              <input
                                type="date"
                                name="enrollment_date"
                                value={assignmentForm.enrollment_date}
                                onChange={handleAssignmentChange}
                                required
                              />
                            </label>

                            <label>
                              Enrollment remarks
                              <input
                                name="remarks"
                                value={assignmentForm.remarks}
                                onChange={handleAssignmentChange}
                                placeholder="Optional enrollment notes"
                              />
                            </label>
                          </>
                        )}

                        {academicSessions.length === 0 &&
                          !loadingAcademicOptions && (
                            <p className="student-assignment-warning">
                              No academic session found. Create an academic
                              session in Academic Setup first.
                            </p>
                          )}

                        {academicClasses.length === 0 &&
                          !loadingAcademicOptions && (
                            <p className="student-assignment-warning">
                              No classes found. Create your class levels and
                              classes in Academic Setup first.
                            </p>
                          )}
                      </div>
                    )}
                  </div>
                )}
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
                  disabled={saving || (loadingAcademicOptions && assignToClass)}
                >
                  {saving
                    ? 'Saving...'
                    : editingStudent
                      ? 'Save changes'
                      : pendingEnrollmentStudentId
                        ? 'Retry class assignment'
                        : assignToClass
                          ? 'Register & assign to class'
                          : 'Register student'}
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
              <button
                type="button"
                className="student-add-button"
                onClick={() => openEditStudent(selectedStudent)}
              >
                <Pencil size={17} />
                Edit student
              </button>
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
