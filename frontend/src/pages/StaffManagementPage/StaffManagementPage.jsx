import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Users,
  UserRound,
  GraduationCap,
  Building2,
  Plus,
  RefreshCw,
  Pencil,
  Eye,
  X,
  AlertCircle,
  CheckCircle2,
  Search,
  Mail,
  Phone,
  BriefcaseBusiness,
  CalendarDays,
} from 'lucide-react';

import staffService from '../../services/staffService';
import academicService from '../../services/academicService';
import StaffInvitationsPanel from '../../components/StaffInvitationsPanel/StaffInvitationsPanel';
import './StaffManagementPage.css';

const tabs = [
  { id: 'staff', label: 'Staff Directory', icon: Users },
  { id: 'departments', label: 'Departments', icon: Building2 },
  { id: 'assignments', label: 'Class Teachers', icon: GraduationCap },
  { id: 'invitations', label: 'Invitations', icon: Mail },
];

const emptyStaffForm = {
  staff_number: '',
  first_name: '',
  middle_name: '',
  last_name: '',
  date_of_birth: '',
  gender: '',
  email: '',
  phone_number: '',
  alternative_phone_number: '',
  address: '',
  staff_type: 'teaching',
  department: '',
  job_title: '',
  employment_type: 'full_time',
  employment_date: '',
  termination_date: '',
  status: 'active',
  notes: '',
};

const emptyDepartmentForm = {
  name: '',
  description: '',
  is_active: true,
};

const emptyAssignmentForm = {
  staff: '',
  school_class: '',
  session: '',
};

const staffTypeLabels = {
  teaching: 'Teaching',
  non_teaching: 'Non-teaching',
};

const statusLabels = {
  active: 'Active',
  on_leave: 'On leave',
  suspended: 'Suspended',
  terminated: 'Terminated',
};

const employmentLabels = {
  full_time: 'Full-time',
  part_time: 'Part-time',
  contract: 'Contract',
  temporary: 'Temporary',
  volunteer: 'Volunteer',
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
    return 'You do not have permission to manage staff in this school.';
  }

  if (error?.response?.status === 404) {
    return 'The requested record could not be found.';
  }

  return 'Something went wrong. Please try again.';
}

function getId(value) {
  if (value && typeof value === 'object') return value.id || '';
  return value || '';
}

function getStaffName(staff) {
  if (!staff) return 'Unknown staff member';

  return (
    staff.full_name ||
    [staff.first_name, staff.middle_name, staff.last_name]
      .filter(Boolean)
      .join(' ') ||
    'Unnamed staff member'
  );
}

function getClassName(item) {
  if (!item) return '—';

  return (
    item.full_name ||
    item.name ||
    item.class_name ||
    item.school_class_name ||
    'Class'
  );
}

function formatDate(value) {
  if (!value) return '—';

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return '—';

  return date.toLocaleDateString('en-NG', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

function getInitials(staff) {
  const first = staff?.first_name?.[0] || '';
  const last = staff?.last_name?.[0] || '';

  return `${first}${last}`.toUpperCase() || 'ST';
}

function StaffManagementPage() {
  const { schoolId } = useParams();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState('staff');

  const [staff, setStaff] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [classes, setClasses] = useState([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [typeFilter, setTypeFilter] = useState('all');

  const [showForm, setShowForm] = useState(false);
  const [showDetails, setShowDetails] = useState(false);
  const [editingRecord, setEditingRecord] = useState(null);
  const [selectedStaff, setSelectedStaff] = useState(null);

  const [staffForm, setStaffForm] = useState(emptyStaffForm);
  const [departmentForm, setDepartmentForm] = useState(emptyDepartmentForm);
  const [assignmentForm, setAssignmentForm] = useState(emptyAssignmentForm);
  const [formError, setFormError] = useState('');

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const [
        staffResponse,
        departmentResponse,
        assignmentResponse,
        sessionResponse,
        classResponse,
      ] = await Promise.all([
        staffService.getStaff(schoolId),
        staffService.getDepartments(schoolId),
        staffService.getClassTeacherAssignments(schoolId),
        academicService.getSessions(schoolId),
        academicService.getClasses(schoolId),
      ]);

      setStaff(getArray(staffResponse));
      setDepartments(getArray(departmentResponse));
      setAssignments(getArray(assignmentResponse));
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

  const filteredStaff = useMemo(() => {
    const query = search.trim().toLowerCase();

    return staff.filter((item) => {
      const name = getStaffName(item).toLowerCase();

      const matchesSearch =
        !query ||
        name.includes(query) ||
        String(item.staff_number || '').toLowerCase().includes(query) ||
        String(item.email || '').toLowerCase().includes(query) ||
        String(item.phone_number || '').toLowerCase().includes(query) ||
        String(item.job_title || '').toLowerCase().includes(query);

      const matchesStatus =
        statusFilter === 'all' || item.status === statusFilter;

      const matchesType =
        typeFilter === 'all' || item.staff_type === typeFilter;

      return matchesSearch && matchesStatus && matchesType;
    });
  }, [staff, search, statusFilter, typeFilter]);

  const teachingCount = staff.filter(
    (item) => item.staff_type === 'teaching'
  ).length;

  const nonTeachingCount = staff.filter(
    (item) => item.staff_type === 'non_teaching'
  ).length;

  const activeCount = staff.filter(
    (item) => item.status === 'active'
  ).length;

  const openStaffForm = (record = null) => {
    setEditingRecord(record);

    if (record) {
      setStaffForm({
        ...emptyStaffForm,
        ...record,
        department: getId(record.department),
        date_of_birth: record.date_of_birth || '',
        employment_date: record.employment_date || '',
        termination_date: record.termination_date || '',
      });
    } else {
      setStaffForm({
        ...emptyStaffForm,
        department: departments.find((item) => item.is_active)?.id || '',
      });
    }

    setFormError('');
    setShowForm(true);
  };

  const openDepartmentForm = (record = null) => {
    setEditingRecord(record);

    setDepartmentForm(
      record
        ? {
            name: record.name || '',
            description: record.description || '',
            is_active: Boolean(record.is_active),
          }
        : emptyDepartmentForm
    );

    setFormError('');
    setShowForm(true);
  };

  const openAssignmentForm = (record = null) => {
    setEditingRecord(record);

    if (record) {
      setAssignmentForm({
        staff: getId(record.staff),
        school_class: getId(record.school_class),
        session: getId(record.session),
      });
    } else {
      setAssignmentForm({
        ...emptyAssignmentForm,
        session:
          sessions.find((item) => item.is_current)?.id ||
          sessions[0]?.id ||
          '',
        school_class: classes.find((item) => item.is_active)?.id || '',
      });
    }

    setFormError('');
    setShowForm(true);
  };

  const closeForm = () => {
    if (saving) return;

    setShowForm(false);
    setEditingRecord(null);
    setFormError('');
  };

  const handleStaffChange = (event) => {
    const { name, value } = event.target;

    setStaffForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const handleDepartmentChange = (event) => {
    const { name, value, type, checked } = event.target;

    setDepartmentForm((previous) => ({
      ...previous,
      [name]: type === 'checkbox' ? checked : value,
    }));
  };

  const handleAssignmentChange = (event) => {
    const { name, value } = event.target;

    setAssignmentForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  // FIXED: Staff registration and update submission.
  const handleStaffSubmit = async (event) => {
    event.preventDefault();

    try {
      setSaving(true);
      setFormError('');
      setSuccess('');

      const payload = { ...staffForm };

      // Only fields configured to accept null should receive null.
      // Optional text fields remain empty strings.
      const nullableFields = [
        'department',
        'date_of_birth',
        'employment_date',
        'termination_date',
      ];

      nullableFields.forEach((key) => {
        if (payload[key] === '') {
          payload[key] = null;
        }
      });

      if (editingRecord) {
        await staffService.updateStaff(
          schoolId,
          editingRecord.id,
          payload
        );

        setSuccess('Staff profile updated successfully.');
      } else {
        await staffService.createStaff(schoolId, payload);

        setSuccess('Staff member registered successfully.');
      }

      setShowForm(false);
      setEditingRecord(null);

      await loadData();
    } catch (err) {
      console.error(
        'Staff registration error:',
        err.response?.data || err
      );

      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDepartmentSubmit = async (event) => {
    event.preventDefault();

    try {
      setSaving(true);
      setFormError('');
      setSuccess('');

      if (editingRecord) {
        await staffService.updateDepartment(
          schoolId,
          editingRecord.id,
          departmentForm
        );

        setSuccess('Department updated successfully.');
      } else {
        await staffService.createDepartment(
          schoolId,
          departmentForm
        );

        setSuccess('Department created successfully.');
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

  const handleAssignmentSubmit = async (event) => {
    event.preventDefault();

    try {
      setSaving(true);
      setFormError('');
      setSuccess('');

      const payload = {
        staff: assignmentForm.staff,
        school_class: assignmentForm.school_class,
        session: assignmentForm.session,
      };

      if (editingRecord) {
        await staffService.updateClassTeacherAssignment(
          schoolId,
          editingRecord.id,
          payload
        );

        setSuccess('Class teacher assignment updated successfully.');
      } else {
        await staffService.createClassTeacherAssignment(
          schoolId,
          payload
        );

        setSuccess('Class teacher assigned successfully.');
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

  const openDetails = async (record) => {
    try {
      setSelectedStaff(record);
      setShowDetails(true);

      const response = await staffService.getStaffMember(
        schoolId,
        record.id
      );

      setSelectedStaff(response?.data ?? response);
    } catch {
      // Keep the directory record visible if the detail request fails.
    }
  };

  const getDepartmentName = (value) => {
    if (!value) return 'Unassigned';
    if (typeof value === 'object') return value.name || 'Unassigned';

    return (
      departments.find((item) => item.id === value)?.name ||
      'Unassigned'
    );
  };

  const getAssignmentStaff = (assignment) => {
    if (assignment.staff && typeof assignment.staff === 'object') {
      return getStaffName(assignment.staff);
    }

    return (
      staff.find((item) => item.id === assignment.staff)?.full_name ||
      getStaffName(staff.find((item) => item.id === assignment.staff))
    );
  };

  const getAssignmentClass = (assignment) => {
    if (
      assignment.school_class &&
      typeof assignment.school_class === 'object'
    ) {
      return getClassName(assignment.school_class);
    }

    return getClassName(
      classes.find((item) => item.id === assignment.school_class)
    );
  };

  const renderStaffForm = () => (
    <form onSubmit={handleStaffSubmit}>
      <div className="staff-form-grid">
        <label>
          Staff number *
          <input
            name="staff_number"
            value={staffForm.staff_number || ''}
            onChange={handleStaffChange}
            placeholder="e.g. STF-001"
            required
          />
        </label>

        <label>
          Staff type *
          <select
            name="staff_type"
            value={staffForm.staff_type}
            onChange={handleStaffChange}
            required
          >
            <option value="teaching">Teaching</option>
            <option value="non_teaching">Non-teaching</option>
          </select>
        </label>

        <label>
          First name *
          <input
            name="first_name"
            value={staffForm.first_name}
            onChange={handleStaffChange}
            required
          />
        </label>

        <label>
          Last name *
          <input
            name="last_name"
            value={staffForm.last_name}
            onChange={handleStaffChange}
            required
          />
        </label>

        <label>
          Middle name
          <input
            name="middle_name"
            value={staffForm.middle_name}
            onChange={handleStaffChange}
          />
        </label>

        <label>
          Gender
          <select
            name="gender"
            value={staffForm.gender || ''}
            onChange={handleStaffChange}
          >
            <option value="">Select gender</option>
            <option value="male">Male</option>
            <option value="female">Female</option>
            <option value="other">Other</option>
          </select>
        </label>

        <label>
          Date of birth
          <input
            type="date"
            name="date_of_birth"
            value={staffForm.date_of_birth || ''}
            onChange={handleStaffChange}
          />
        </label>

        <label>
          Email address
          <input
            type="email"
            name="email"
            value={staffForm.email || ''}
            onChange={handleStaffChange}
            placeholder="staff@example.com"
          />
        </label>

        <label>
          Phone number
          <input
            name="phone_number"
            value={staffForm.phone_number || ''}
            onChange={handleStaffChange}
          />
        </label>

        <label>
          Alternative phone
          <input
            name="alternative_phone_number"
            value={staffForm.alternative_phone_number || ''}
            onChange={handleStaffChange}
          />
        </label>

        <label>
          Job title *
          <input
            name="job_title"
            value={staffForm.job_title || ''}
            onChange={handleStaffChange}
            placeholder="e.g. Mathematics Teacher"
            required
          />
        </label>

        <label>
          Department
          <select
            name="department"
            value={staffForm.department || ''}
            onChange={handleStaffChange}
          >
            <option value="">No department</option>

            {departments
              .filter(
                (item) =>
                  item.is_active ||
                  item.id === staffForm.department
              )
              .map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
          </select>
        </label>

        <label>
          Employment type
          <select
            name="employment_type"
            value={staffForm.employment_type || 'full_time'}
            onChange={handleStaffChange}
          >
            {Object.entries(employmentLabels).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>

        <label>
          Employment date
          <input
            type="date"
            name="employment_date"
            value={staffForm.employment_date || ''}
            onChange={handleStaffChange}
          />
        </label>

        <label>
          Staff status
          <select
            name="status"
            value={staffForm.status}
            onChange={handleStaffChange}
          >
            {Object.entries(statusLabels).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>

        <label className="staff-form-full">
          Address
          <textarea
            name="address"
            rows="2"
            value={staffForm.address || ''}
            onChange={handleStaffChange}
          />
        </label>

        <label className="staff-form-full">
          Notes
          <textarea
            name="notes"
            rows="3"
            value={staffForm.notes || ''}
            onChange={handleStaffChange}
            placeholder="Additional information about this staff member"
          />
        </label>
      </div>

      <div className="staff-form-actions">
        <button
          type="button"
          className="staff-cancel-button"
          onClick={closeForm}
          disabled={saving}
        >
          Cancel
        </button>

        <button
          type="submit"
          className="staff-primary-button"
          disabled={saving}
        >
          {saving
            ? 'Saving...'
            : editingRecord
              ? 'Save changes'
              : 'Register staff'}
        </button>
      </div>
    </form>
  );

  const renderDepartmentForm = () => (
    <form onSubmit={handleDepartmentSubmit}>
      <div className="staff-form-grid">
        <label className="staff-form-full">
          Department name *
          <input
            name="name"
            value={departmentForm.name}
            onChange={handleDepartmentChange}
            placeholder="e.g. Science Department"
            required
          />
        </label>

        <label className="staff-form-full">
          Description
          <textarea
            name="description"
            rows="3"
            value={departmentForm.description}
            onChange={handleDepartmentChange}
            placeholder="Brief description of this department"
          />
        </label>

        <label className="staff-checkbox-field staff-form-full">
          <input
            type="checkbox"
            name="is_active"
            checked={Boolean(departmentForm.is_active)}
            onChange={handleDepartmentChange}
          />
          Active department
        </label>
      </div>

      <div className="staff-form-actions">
        <button
          type="button"
          className="staff-cancel-button"
          onClick={closeForm}
          disabled={saving}
        >
          Cancel
        </button>

        <button
          type="submit"
          className="staff-primary-button"
          disabled={saving}
        >
          {saving
            ? 'Saving...'
            : editingRecord
              ? 'Save changes'
              : 'Create department'}
        </button>
      </div>
    </form>
  );

  const renderAssignmentForm = () => {
    const eligibleTeachers = staff.filter(
      (item) =>
        item.staff_type === 'teaching' &&
        item.status === 'active'
    );

    return (
      <form onSubmit={handleAssignmentSubmit}>
        <div className="staff-form-grid">
          <label className="staff-form-full">
            Teaching staff member *
            <select
              name="staff"
              value={assignmentForm.staff}
              onChange={handleAssignmentChange}
              required
            >
              <option value="">Select teacher</option>

              {eligibleTeachers.map((item) => (
                <option key={item.id} value={item.id}>
                  {getStaffName(item)} ({item.staff_number})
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

              {classes
                .filter((item) => item.is_active)
                .map((item) => (
                  <option key={item.id} value={item.id}>
                    {getClassName(item)}
                  </option>
                ))}
            </select>
          </label>

          <label>
            Academic session *
            <select
              name="session"
              value={assignmentForm.session}
              onChange={handleAssignmentChange}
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
        </div>

        {eligibleTeachers.length === 0 && (
          <p className="staff-inline-warning">
            There are no active teaching staff members available.
            Register a teaching staff member first.
          </p>
        )}

        <div className="staff-form-actions">
          <button
            type="button"
            className="staff-cancel-button"
            onClick={closeForm}
            disabled={saving}
          >
            Cancel
          </button>

          <button
            type="submit"
            className="staff-primary-button"
            disabled={saving || eligibleTeachers.length === 0}
          >
            {saving
              ? 'Saving...'
              : editingRecord
                ? 'Save assignment'
                : 'Assign class teacher'}
          </button>
        </div>
      </form>
    );
  };

  const getFormTitle = () => {
    if (activeTab === 'staff') {
      return `${editingRecord ? 'Edit' : 'Register'} staff member`;
    }

    if (activeTab === 'departments') {
      return `${editingRecord ? 'Edit' : 'Create'} department`;
    }

    return `${editingRecord ? 'Edit' : 'Create'} class teacher assignment`;
  };

  const openCurrentForm = () => {
    if (activeTab === 'staff') openStaffForm();
    if (activeTab === 'departments') openDepartmentForm();
    if (activeTab === 'assignments') openAssignmentForm();
  };

  const getPrimaryLabel = () => {
    if (activeTab === 'staff') return 'Register staff';
    if (activeTab === 'departments') return 'Add department';
    return 'Assign class teacher';
  };

  return (
    <div className="staff-directory">
      <header className="staff-directory-header">
        <button
          type="button"
          className="staff-back-button"
          onClick={() => navigate(`/schools/${schoolId}`)}
        >
          <ArrowLeft size={17} />
          Back to overview
        </button>

        <div className="staff-header-main">
          <div>
            <span className="staff-eyebrow">SCHOOL MANAGEMENT</span>
            <h1>Staff Management</h1>
            <p>
              Manage your school's workforce, departments and class teachers.
            </p>
          </div>

          {activeTab !== 'invitations' && (
            <button
              type="button"
              className="staff-refresh-button"
              onClick={loadData}
              disabled={loading}
              title="Refresh records"
            >
              <RefreshCw size={17} />
            </button>
          )}
        </div>
      </header>

      {success && (
        <div className="staff-success-message">
          <CheckCircle2 size={17} />
          <span>{success}</span>
          <button type="button" onClick={() => setSuccess('')}>
            <X size={15} />
          </button>
        </div>
      )}

      {error && (
        <div className="staff-error">
          <AlertCircle size={17} />
          <span>{error}</span>
          <button type="button" onClick={loadData}>
            Try again
          </button>
        </div>
      )}

      <section className="staff-stat-grid">
        <div className="staff-stat-card">
          <div className="staff-stat-icon purple">
            <Users size={21} />
          </div>
          <div>
            <span>Total staff</span>
            <strong>{staff.length}</strong>
          </div>
        </div>

        <div className="staff-stat-card">
          <div className="staff-stat-icon green">
            <GraduationCap size={21} />
          </div>
          <div>
            <span>Teaching staff</span>
            <strong>{teachingCount}</strong>
          </div>
        </div>

        <div className="staff-stat-card">
          <div className="staff-stat-icon orange">
            <BriefcaseBusiness size={21} />
          </div>
          <div>
            <span>Non-teaching staff</span>
            <strong>{nonTeachingCount}</strong>
          </div>
        </div>

        <div className="staff-stat-card">
          <div className="staff-stat-icon blue">
            <UserRound size={21} />
          </div>
          <div>
            <span>Active staff</span>
            <strong>{activeCount}</strong>
          </div>
        </div>
      </section>

      <section className="staff-panel">
        <div className="staff-tabs">
          {tabs.map((tab) => {
            const Icon = tab.icon;

            return (
              <button
                type="button"
                key={tab.id}
                className={activeTab === tab.id ? 'active' : ''}
                onClick={() => {
                  setActiveTab(tab.id);
                  setSearch('');
                  setStatusFilter('all');
                  setTypeFilter('all');
                }}
              >
                <Icon size={17} />
                {tab.label}
              </button>
            );
          })}
        </div>

        <div className="staff-panel-heading">
          <div>
            <h2>
              {activeTab === 'staff'
                ? 'Staff directory'
                : activeTab === 'departments'
                  ? 'Departments'
                  : activeTab === 'assignments'
                    ? 'Class teacher assignments'
                    : 'School invitations'}
            </h2>

            <p>
              {activeTab === 'staff'
                ? 'View and manage all staff members in this school.'
                : activeTab === 'departments'
                  ? 'Organise staff into departments.'
                  : activeTab === 'assignments'
                    ? 'Assign teaching staff to classes for each academic session.'
                    : 'Invite people to join your school and manage their invitations.'}
            </p>
          </div>

          <button
            type="button"
            className="staff-refresh-button"
            onClick={loadData}
            disabled={loading}
            title="Refresh records"
          >
            <RefreshCw size={17} />
          </button>
        </div>

        {activeTab === 'staff' && (
          <div className="staff-toolbar">
            <div className="staff-search">
              <Search size={17} />
              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search by name, staff number, email or phone..."
              />
            </div>

            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              aria-label="Filter by staff status"
            >
              <option value="all">All statuses</option>

              {Object.entries(statusLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>

            <select
              value={typeFilter}
              onChange={(event) => setTypeFilter(event.target.value)}
              aria-label="Filter by staff type"
            >
              <option value="all">All staff types</option>
              <option value="teaching">Teaching</option>
              <option value="non_teaching">Non-teaching</option>
            </select>
          </div>
        )}

        {loading ? (
          <div className="staff-loading">
            <RefreshCw className="staff-spinner" size={25} />
            <p>Loading staff records...</p>
          </div>
        ) : activeTab === 'invitations' ? (
          <StaffInvitationsPanel schoolId={schoolId} />
        ) : activeTab === 'staff' ? (
          filteredStaff.length === 0 ? (
            <div className="staff-empty">
              <div className="staff-empty-icon">
                <Users size={27} />
              </div>

              <h3>
                {staff.length
                  ? 'No matching staff members'
                  : 'No staff members yet'}
              </h3>

              <p>
                {staff.length
                  ? 'Try changing your search or filters.'
                  : 'Register your first staff member to start building your school workforce.'}
              </p>

              {!staff.length && (
                <button
                  type="button"
                  className="staff-add-button"
                  onClick={() => openStaffForm()}
                >
                  <Plus size={17} />
                  Register first staff member
                </button>
              )}
            </div>
          ) : (
            <div className="staff-table-wrapper">
              <table className="staff-table">
                <thead>
                  <tr>
                    <th>Staff member</th>
                    <th>Staff number</th>
                    <th>Staff type</th>
                    <th>Department</th>
                    <th>Job title</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredStaff.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <div className="staff-name-cell">
                          <div className="staff-avatar">
                            {getInitials(item)}
                          </div>

                          <div>
                            <strong>{getStaffName(item)}</strong>
                            <span>
                              {item.email ||
                                item.phone_number ||
                                'No contact details'}
                            </span>
                          </div>
                        </div>
                      </td>

                      <td>{item.staff_number}</td>

                      <td>
                        {staffTypeLabels[item.staff_type] || item.staff_type}
                      </td>

                      <td>{getDepartmentName(item.department)}</td>

                      <td>{item.job_title || '—'}</td>

                      <td>
                        <span
                          className={`staff-status staff-status-${item.status}`}
                        >
                          {statusLabels[item.status] || item.status}
                        </span>
                      </td>

                      <td>
                        <div className="staff-row-actions">
                          <button
                            type="button"
                            className="staff-view-button"
                            onClick={() => openDetails(item)}
                          >
                            <Eye size={14} />
                            View
                          </button>

                          <button
                            type="button"
                            className="staff-view-button"
                            onClick={() => openStaffForm(item)}
                          >
                            <Pencil size={14} />
                            Edit
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="staff-table-footer">
                Showing {filteredStaff.length} of {staff.length} staff members
              </div>
            </div>
          )
        ) : activeTab === 'departments' ? (
          departments.length === 0 ? (
            <div className="staff-empty">
              <div className="staff-empty-icon">
                <Building2 size={27} />
              </div>

              <h3>No departments yet</h3>
              <p>Create departments to organise your school's staff.</p>

              <button
                type="button"
                className="staff-add-button"
                onClick={() => openDepartmentForm()}
              >
                <Plus size={17} />
                Add first department
              </button>
            </div>
          ) : (
            <div className="staff-table-wrapper">
              <table className="staff-table">
                <thead>
                  <tr>
                    <th>Department</th>
                    <th>Description</th>
                    <th>Staff members</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {departments.map((department) => (
                    <tr key={department.id}>
                      <td>
                        <strong>{department.name}</strong>
                      </td>

                      <td>{department.description || '—'}</td>

                      <td>
                        {staff.filter(
                          (item) =>
                            getId(item.department) === department.id
                        ).length}
                      </td>

                      <td>
                        <span
                          className={`staff-status ${
                            department.is_active
                              ? 'staff-status-active'
                              : 'staff-status-inactive'
                          }`}
                        >
                          {department.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </td>

                      <td>
                        <button
                          type="button"
                          className="staff-view-button"
                          onClick={() => openDepartmentForm(department)}
                        >
                          <Pencil size={14} />
                          Edit
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : assignments.length === 0 ? (
          <div className="staff-empty">
            <div className="staff-empty-icon">
              <GraduationCap size={27} />
            </div>

            <h3>No class teachers assigned</h3>
            <p>
              Assign a teaching staff member to a class and academic session.
            </p>

            <button
              type="button"
              className="staff-add-button"
              onClick={() => openAssignmentForm()}
              disabled={
                !staff.some(
                  (item) =>
                    item.staff_type === 'teaching' &&
                    item.status === 'active'
                ) ||
                !classes.length ||
                !sessions.length
              }
            >
              <Plus size={17} />
              Assign class teacher
            </button>
          </div>
        ) : (
          <div className="staff-table-wrapper">
            <table className="staff-table">
              <thead>
                <tr>
                  <th>Teacher</th>
                  <th>Class</th>
                  <th>Academic session</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {assignments.map((assignment) => (
                  <tr key={assignment.id}>
                    <td>
                      <div className="staff-name-cell">
                        <div className="staff-avatar">
                          {getInitials(
                            typeof assignment.staff === 'object'
                              ? assignment.staff
                              : staff.find(
                                  (item) => item.id === assignment.staff
                                )
                          )}
                        </div>

                        <div>
                          <strong>{getAssignmentStaff(assignment)}</strong>
                          <span>Class teacher</span>
                        </div>
                      </div>
                    </td>

                    <td>{getAssignmentClass(assignment)}</td>

                    <td>
                      {assignment.session_name ||
                        assignment.session?.name ||
                        sessions.find(
                          (item) => item.id === assignment.session
                        )?.name ||
                        '—'}
                    </td>

                    <td>
                      <button
                        type="button"
                        className="staff-view-button"
                        onClick={() => openAssignmentForm(assignment)}
                      >
                        <Pencil size={14} />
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
          className="staff-modal-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) closeForm();
          }}
        >
          <div className="staff-modal">
            <div className="staff-modal-heading">
              <div>
                <span>STAFF MANAGEMENT</span>
                <h2>{getFormTitle()}</h2>
                <p>Enter the information below to continue.</p>
              </div>

              <button
                type="button"
                onClick={closeForm}
                aria-label="Close"
              >
                <X size={19} />
              </button>
            </div>

            {formError && (
              <div className="staff-form-error">
                <AlertCircle size={17} />
                {formError}
              </div>
            )}

            {activeTab === 'staff' && renderStaffForm()}
            {activeTab === 'departments' && renderDepartmentForm()}
            {activeTab === 'assignments' && renderAssignmentForm()}
          </div>
        </div>
      )}

      {showDetails && selectedStaff && (
        <div
          className="staff-modal-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setShowDetails(false);
            }
          }}
        >
          <div className="staff-details-modal">
            <div className="staff-modal-heading">
              <div>
                <span>STAFF PROFILE</span>
                <h2>Staff details</h2>
                <p>
                  View the information recorded for this staff member.
                </p>
              </div>

              <button
                type="button"
                onClick={() => setShowDetails(false)}
                aria-label="Close"
              >
                <X size={19} />
              </button>
            </div>

            <div className="staff-details-profile">
              <div className="staff-details-avatar">
                {getInitials(selectedStaff)}
              </div>

              <div>
                <h3>{getStaffName(selectedStaff)}</h3>
                <span>{selectedStaff.staff_number}</span>

                <div>
                  <span
                    className={`staff-status staff-status-${selectedStaff.status}`}
                  >
                    {statusLabels[selectedStaff.status] ||
                      selectedStaff.status}
                  </span>
                </div>
              </div>
            </div>

            <div className="staff-details-grid">
              <div>
                <span>Staff type</span>
                <strong>
                  {staffTypeLabels[selectedStaff.staff_type] ||
                    selectedStaff.staff_type ||
                    '—'}
                </strong>
              </div>

              <div>
                <span>Job title</span>
                <strong>{selectedStaff.job_title || '—'}</strong>
              </div>

              <div>
                <span>Department</span>
                <strong>
                  {getDepartmentName(selectedStaff.department)}
                </strong>
              </div>

              <div>
                <span>Employment type</span>
                <strong>
                  {employmentLabels[selectedStaff.employment_type] ||
                    selectedStaff.employment_type ||
                    '—'}
                </strong>
              </div>

              <div>
                <span>
                  <Mail size={13} /> Email
                </span>
                <strong>{selectedStaff.email || '—'}</strong>
              </div>

              <div>
                <span>
                  <Phone size={13} /> Phone
                </span>
                <strong>{selectedStaff.phone_number || '—'}</strong>
              </div>

              <div>
                <span>
                  <CalendarDays size={13} /> Date of birth
                </span>
                <strong>{formatDate(selectedStaff.date_of_birth)}</strong>
              </div>

              <div>
                <span>
                  <CalendarDays size={13} /> Employment date
                </span>
                <strong>{formatDate(selectedStaff.employment_date)}</strong>
              </div>

              <div className="staff-details-full">
                <span>Address</span>
                <strong>{selectedStaff.address || '—'}</strong>
              </div>

              <div className="staff-details-full">
                <span>Notes</span>
                <strong>{selectedStaff.notes || '—'}</strong>
              </div>
            </div>

            <div className="staff-details-actions">
              <button
                type="button"
                className="staff-cancel-button"
                onClick={() => setShowDetails(false)}
              >
                Close
              </button>

              <button
                type="button"
                className="staff-primary-button"
                onClick={() => {
                  setShowDetails(false);
                  openStaffForm(selectedStaff);
                }}
              >
                <Pencil size={15} />
                Edit profile
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default StaffManagementPage;