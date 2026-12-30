import {
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import SchoolContext from '../../context/SchoolContext';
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
  { id: 'former', label: 'Former Staff', icon: UserRound },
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

const schoolRoleLabels = {
  school_owner: 'School Owner',
  school_admin: 'School Admin',
  headmaster: 'Headmaster',
  headmistress: 'Headmistress',
  head_of_school: 'Head of School',
  principal: 'Principal',
  vice_principal: 'Vice Principal',
  it_administrator: 'IT Administrator',
  accountant: 'Accountant',
  teacher: 'Teacher',
  staff: 'Staff',
  parent: 'Parent',
  student: 'Student',
};

  const staffRoleOptions = [
    'teacher',
    'principal',
    'headmaster',
    'headmistress',
    'head_of_school',
    'vice_principal',
    'it_administrator',
    'accountant',
    'staff',
  ];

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

  const { selectedRole } = useContext(SchoolContext);

  const canManageFormerStaff = [
    'school_owner',
    'it_administrator',
  ].includes(selectedRole);

  const [activeTab, setActiveTab] = useState('staff');

  const [staff, setStaff] = useState([]);
  const [formerStaff, setFormerStaff] = useState([]);
  const [removingStaffId, setRemovingStaffId] = useState(null);
  const [restoringStaffId, setRestoringStaffId] = useState(null);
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

  const [roleToAdd, setRoleToAdd] = useState('');
  const [currentRole, setCurrentRole] = useState('');
  const [replacementRole, setReplacementRole] = useState('');
  const [roleToRemove, setRoleToRemove] = useState('');

  const [roleSaving, setRoleSaving] = useState(false);
  const [roleError, setRoleError] = useState('');
  const [roleSuccess, setRoleSuccess] = useState('');

  const [staffForm, setStaffForm] = useState(emptyStaffForm);
  const [departmentForm, setDepartmentForm] = useState(emptyDepartmentForm);
  const [assignmentForm, setAssignmentForm] = useState(emptyAssignmentForm);
  const [formError, setFormError] = useState('');

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const results = await Promise.allSettled([
        staffService.getStaff(schoolId),
        staffService.getDepartments(schoolId),
        staffService.getClassTeacherAssignments(schoolId),
        academicService.getSessions(schoolId),
        academicService.getClasses(schoolId),
        canManageFormerStaff
          ? staffService.getFormerStaff(schoolId)
          : Promise.resolve([]),
      ]);

      const [
        staffResult,
        departmentResult,
        assignmentResult,
        sessionResult,
        classResult,
        formerStaffResult,
      ] = results;

      // Staff profiles are essential to this page.
      if (staffResult.status === 'rejected') {
        throw staffResult.reason;
      }

      setStaff(getArray(staffResult.value));

      if (canManageFormerStaff) {
        if (formerStaffResult.status === 'rejected') {
          throw formerStaffResult.reason;
        }

        setFormerStaff(getArray(formerStaffResult.value));
      } else {
        setFormerStaff([]);
      }

      // These supporting datasets may be unavailable to some roles.
      setDepartments(
        departmentResult.status === 'fulfilled'
          ? getArray(departmentResult.value)
          : []
      );

      setAssignments(
        assignmentResult.status === 'fulfilled'
          ? getArray(assignmentResult.value)
          : []
      );

      setSessions(
        sessionResult.status === 'fulfilled'
          ? getArray(sessionResult.value)
          : []
      );

      setClasses(
        classResult.status === 'fulfilled'
          ? getArray(classResult.value)
          : []
      );
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [schoolId, canManageFormerStaff]);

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

  const openStaffForm = async (record) => {
    if (!record) return;

    setEditingRecord(record);
    setSelectedStaff(record);

    setRoleToAdd('');
    setCurrentRole('');
    setReplacementRole('');
    setRoleError('');
    setRoleSuccess('');
    setRoleToRemove('');

    setStaffForm({
      ...emptyStaffForm,
      ...record,
      department: getId(record.department),
      date_of_birth: record.date_of_birth || '',
      employment_date: record.employment_date || '',
      termination_date: record.termination_date || '',
    });

    setFormError('');
    setShowForm(true);

    try {
      const response = await staffService.getStaffMember(
        schoolId,
        record.id
      );

      const detailedStaff = response?.data ?? response;

      setSelectedStaff(detailedStaff);
    } catch (err) {
      console.error(
        'Unable to load detailed staff profile:',
        err.response?.data || err
      );
    }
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

  // Update an existing staff profile.
  const handleStaffSubmit = async (event) => {
    event.preventDefault();

    if (!editingRecord) return;

    try {
      setSaving(true);
      setFormError('');
      setSuccess('');

      const payload = { ...staffForm };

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

      await staffService.updateStaff(
        schoolId,
        editingRecord.id,
        payload
      );

      setSuccess('Staff profile updated successfully.');

      setShowForm(false);
      setEditingRecord(null);

      await loadData();
    } catch (err) {
      console.error(
        'Staff profile update error:',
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
      setRoleToAdd('');
      setCurrentRole('');
      setReplacementRole('');
      setRoleToRemove('');
      setRoleError('');
      setRoleSuccess('');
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


  const handleRoleManagement = async (action) => {
    if (!selectedStaff) return;

    const role = action === 'add' ? roleToAdd : replacementRole;

    if (action === 'remove' && !roleToRemove) {
      setRoleError('Please select a role to remove.');
      return;
    }

    if (action !== 'remove' && !role) {
      setRoleError('Please select a role.');
      return;
    }

    if (action === 'change' && !currentRole) {
      setRoleError('Please select the existing role to change.');
      return;
    }

    if (
    action === 'remove' &&
    !window.confirm(
      `Are you sure you want to remove the ${
        schoolRoleLabels[roleToRemove] || roleToRemove
      } role from this staff member?`
    )
  ) {
    return;
  }

    setRoleSaving(true);
    setRoleError('');
    setRoleSuccess('');

    try {
      let result;

      if (action === 'add') {
        result = await staffService.addStaffRole(
          schoolId,
          selectedStaff.id,
          role
        );
      } else if (action === 'change') {
        result = await staffService.changeStaffRole(
          schoolId,
          selectedStaff.id,
          currentRole,
          role
        );
      } else if (action === 'remove') {
        result = await staffService.removeStaffRole(
          schoolId,
          selectedStaff.id,
          roleToRemove
        );
      }

      const response = await staffService.getStaffMember(
        schoolId,
        selectedStaff.id
      );

      const refreshedStaff = response?.data ?? response;

      setSelectedStaff(refreshedStaff);

      setStaff((previousStaff) =>
        previousStaff.map((record) =>
          record.id === refreshedStaff.id
            ? { ...record, ...refreshedStaff }
            : record
        )
      );

      setRoleToAdd('');
      setCurrentRole('');
      setReplacementRole('');
      setRoleToRemove('');

      setRoleSuccess(
        result?.detail ||
          (action === 'add'
            ? 'Staff role added successfully.'
            : action === 'change'
              ? 'Staff role changed successfully.'
              : 'Staff role removed successfully.')
      );
    } catch (requestError) {
      setRoleError(getErrorMessage(requestError));
    } finally {
      setRoleSaving(false);
    }
  };

  const handleRemoveStaff = async (member) => {
  const confirmed = window.confirm(
    `Are you sure you want to remove ${member.full_name} from the active staff directory? Their historical records will be preserved, but their school access will be revoked.`
  );

  if (!confirmed) return;

  try {
    setRemovingStaffId(member.id);
    setError('');
    setSuccess('');

    await staffService.removeStaff(schoolId, member.id);

    setSuccess(`${member.full_name} has been removed successfully.`);

    setShowDetails(false);
    setSelectedStaff(null);

    await loadData();
  } catch (err) {
    setError(
      err.response?.data?.detail ||
      'Unable to remove this staff member.'
    );
  } finally {
    setRemovingStaffId(null);
  }
};

  const handleRestoreStaff = async (member) => {
    const confirmed = window.confirm(
      `Restore ${member.full_name} to the active staff directory?`
    );

    if (!confirmed) return;

    try {
      setRestoringStaffId(member.id);
      setError('');
      setSuccess('');

      await staffService.restoreStaff(schoolId, member.id);

      setSuccess(`${member.full_name} has been restored successfully.`);

      setShowDetails(false);
      setSelectedStaff(null);

      await loadData();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to restore this staff member.'
      );
    } finally {
      setRestoringStaffId(null);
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

              {editingRecord && (
                <div className="staff-roles-section staff-edit-roles-section">
                  <div className="staff-roles-heading">
                    <div>
                      <h3>School roles</h3>
                      <p>
                        Manage the login permissions assigned to this staff member.
                      </p>
                    </div>
                  </div>

                  {roleError && (
                    <div className="staff-role-feedback staff-role-error">
                      <AlertCircle size={16} />
                      <span>{roleError}</span>
                    </div>
                  )}

                  {roleSuccess && (
                    <div className="staff-role-feedback staff-role-success">
                      <CheckCircle2 size={16} />
                      <span>{roleSuccess}</span>
                    </div>
                  )}

                  {!selectedStaff?.user ? (
                    <p className="staff-roles-notice">
                      This staff profile has no linked login account. Link an account
                      before assigning school roles.
                    </p>
                  ) : (
                    <>
                      <div className="staff-current-roles">
                        <strong>Current roles</strong>

                        <div className="staff-role-list">
                          {(selectedStaff.roles || []).length > 0 ? (
                            selectedStaff.roles.map((role) => (
                              <span className="staff-role-chip" key={role}>
                                {schoolRoleLabels[role] || role}
                              </span>
                            ))
                          ) : (
                            <span className="staff-roles-empty">
                              No active school roles.
                            </span>
                          )}
                        </div>
                      </div>

                      <div className="staff-role-form">
                        <label htmlFor="edit-staff-add-role">
                          Add another role
                        </label>

                        <div className="staff-role-controls">
                          <select
                            id="edit-staff-add-role"
                            value={roleToAdd}
                            onChange={(event) => {
                              setRoleToAdd(event.target.value);
                              setRoleError('');
                              setRoleSuccess('');
                            }}
                            disabled={roleSaving}
                          >
                            <option value="">Select a role</option>

                            {staffRoleOptions
                              .filter(
                                (role) =>
                                  !(selectedStaff.roles || []).includes(role)
                              )
                              .map((role) => (
                                <option key={role} value={role}>
                                  {schoolRoleLabels[role]}
                                </option>
                              ))}
                          </select>

                          <button
                            type="button"
                            onClick={() => handleRoleManagement('add')}
                            disabled={roleSaving || !roleToAdd}
                          >
                            {roleSaving ? 'Saving...' : 'Add role'}
                          </button>
                        </div>
                      </div>

                      <div className="staff-role-form">
                        <label htmlFor="edit-staff-current-role">
                          Change an existing role
                        </label>

                        <div className="staff-role-controls staff-role-change-controls">
                          <select
                            id="edit-staff-current-role"
                            value={currentRole}
                            onChange={(event) => {
                              setCurrentRole(event.target.value);
                              setReplacementRole('');
                              setRoleError('');
                              setRoleSuccess('');
                            }}
                            disabled={roleSaving}
                          >
                            <option value="">Select current role</option>

                            {(selectedStaff.roles || [])
                              .filter(
                                (role) =>
                                  role !== 'school_owner' &&
                                  role !== 'school_admin'
                              )
                              .map((role) => (
                                <option key={role} value={role}>
                                  {schoolRoleLabels[role] || role}
                                </option>
                              ))}
                          </select>

                          <select
                            value={replacementRole}
                            onChange={(event) => {
                              setReplacementRole(event.target.value);
                              setRoleError('');
                              setRoleSuccess('');
                            }}
                            disabled={roleSaving || !currentRole}
                            aria-label="Select replacement role"
                          >
                            <option value="">Select replacement role</option>

                            {staffRoleOptions
                              .filter(
                                (role) =>
                                  role !== currentRole &&
                                  !(selectedStaff.roles || []).includes(role)
                              )
                              .map((role) => (
                                <option key={role} value={role}>
                                  {schoolRoleLabels[role]}
                                </option>
                              ))}
                          </select>

                          <button
                            type="button"
                            onClick={() => handleRoleManagement('change')}
                            disabled={
                              roleSaving || !currentRole || !replacementRole
                            }
                          >
                            {roleSaving ? 'Saving...' : 'Change role'}
                          </button>
                        </div>
                      </div>


                      <div className="staff-role-form">
                        <label htmlFor="edit-staff-remove-role">
                          Remove an existing role
                        </label>

                        <div className="staff-role-controls">
                          <select
                            id="edit-staff-remove-role"
                            value={roleToRemove}
                            onChange={(event) => {
                              setRoleToRemove(event.target.value);
                              setRoleError('');
                              setRoleSuccess('');
                            }}
                            disabled={roleSaving}
                          >
                            <option value="">Select role to remove</option>

                            {(selectedStaff.roles || [])
                              .filter(
                                (role) =>
                                  role !== 'school_owner' &&
                                  role !== 'school_admin'
                              )
                              .map((role) => (
                                <option key={role} value={role}>
                                  {schoolRoleLabels[role] || role}
                                </option>
                              ))}
                          </select>

                          <button
                            type="button"
                            className="staff-cancel-button"
                            onClick={() => handleRoleManagement('remove')}
                            disabled={roleSaving || !roleToRemove}
                          >
                            {roleSaving ? 'Saving...' : 'Remove role'}
                          </button>
                        </div>
                      </div>


                    </>
                  )}
                </div>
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
          disabled={saving}
        >
          {saving ? 'Saving...' : 'Save changes'}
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
            Staff must join through a school invitation or an approved
            registration application before they can be assigned.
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
      return 'Edit staff member';
    }

    if (activeTab === 'departments') {
      return `${editingRecord ? 'Edit' : 'Create'} department`;
    }

    return `${editingRecord ? 'Edit' : 'Create'} class teacher assignment`;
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
          {tabs
            .filter((tab) => tab.id !== 'former' || canManageFormerStaff)
            .map((tab) => {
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
                : activeTab === 'former'
                  ? 'Former staff'
                  : activeTab === 'departments'
                    ? 'Departments'
                    : activeTab === 'assignments'
                      ? 'Class teacher assignments'
                      : 'School invitations'}
            </h2>

            <p>
              {activeTab === 'staff'
                ? 'View and manage all staff members in this school.'
                : activeTab === 'former'
                  ? 'Review former staff records and restore them when appropriate.'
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
                  : 'No staff members have joined this school yet. You can invite staff members or ask them to apply through your school registration page.'}
              </p>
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
                    <th>Job role</th>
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

                      <td>
                        {item.roles?.length
                          ? item.roles
                              .map((role) => schoolRoleLabels[role] || role)
                              .join(', ')
                          : '—'}
                      </td>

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

                          {canManageFormerStaff && (
                            <button
                              type="button"
                              className="staff-cancel-button"
                              onClick={() => handleRemoveStaff(item)}
                              disabled={removingStaffId === item.id}
                            >
                              {removingStaffId === item.id ? 'Removing...' : 'Remove'}
                            </button>
                          )}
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
                  ) : activeTab === 'former' ? (
                    formerStaff.length === 0 ? (
                      <div className="staff-empty">
                        <div className="staff-empty-icon">
                          <UserRound size={27} />
                        </div>

                        <h3>No former staff records</h3>
                        <p>
                          Staff members removed from the active directory will
                          appear here.
                        </p>
                      </div>
                    ) : (
                      <div className="staff-table-wrapper">
                        <table className="staff-table">
                          <thead>
                            <tr>
                              <th>Staff member</th>
                              <th>Staff number</th>
                              <th>Staff type</th>
                              <th>Job title</th>
                              <th>Termination date</th>
                              <th>Actions</th>
                            </tr>
                          </thead>

                          <tbody>
                            {formerStaff.map((item) => (
                              <tr key={item.id}>
                                <td>
                                  <div className="staff-name-cell">
                                    <div className="staff-avatar">
                                      {getInitials(item)}
                                    </div>

                                    <div>
                                      <strong>{getStaffName(item)}</strong>
                                      <span>Former staff</span>
                                    </div>
                                  </div>
                                </td>

                                <td>{item.staff_number}</td>

                                <td>
                                  {staffTypeLabels[item.staff_type] ||
                                    item.staff_type ||
                                    '—'}
                                </td>

                                <td>{item.job_title || '—'}</td>

                                <td>{formatDate(item.termination_date)}</td>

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
                                      className="staff-add-button"
                                      onClick={() => handleRestoreStaff(item)}
                                      disabled={restoringStaffId === item.id}
                                    >
                                      {restoringStaffId === item.id
                                        ? 'Restoring...'
                                        : 'Restore'}
                                    </button>
                                  </div>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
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
            <div>
              <div className="staff-section-actions">
                <button
                  type="button"
                  className="staff-add-button"
                  onClick={() => openDepartmentForm()}
                >
                  <Plus size={17} />
                  Add Department
                </button>
              </div>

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
          <div>
            <div className="staff-section-actions">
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
                Assign Class Teacher
              </button>
            </div>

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

          {selectedStaff.status !== 'terminated' && (
            <div className="staff-roles-section">
              <div className="staff-roles-heading">
                <div>
                  <h3>School roles</h3>
                  <p>Manage the roles assigned to this staff member.</p>
                </div>
              </div>

              {roleError && (
                <div className="staff-role-feedback staff-role-error">
                  <AlertCircle size={16} />
                  <span>{roleError}</span>
                </div>
              )}

              {roleSuccess && (
                <div className="staff-role-feedback staff-role-success">
                  <CheckCircle2 size={16} />
                  <span>{roleSuccess}</span>
                </div>
              )}

              {!selectedStaff.user ? (
                <p className="staff-roles-notice">
                  This staff profile has no linked login account. Link an account
                  before assigning school roles.
                </p>
              ) : (
                <>
                  <div className="staff-current-roles">
                    <strong>Current roles</strong>

                    <div className="staff-role-list">
                      {(selectedStaff.roles || []).length > 0 ? (
                        selectedStaff.roles.map((role) => (
                          <span className="staff-role-chip" key={role}>
                            {schoolRoleLabels[role] || role}
                          </span>
                        ))
                      ) : (
                        <span className="staff-roles-empty">
                          No active school roles.
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="staff-role-form">
                    <label htmlFor="staff-add-role">Add another role</label>

                    <div className="staff-role-controls">
                      <select
                        id="staff-add-role"
                        value={roleToAdd}
                        onChange={(event) => {
                          setRoleToAdd(event.target.value);
                          setRoleError('');
                          setRoleSuccess('');
                        }}
                        disabled={roleSaving}
                      >
                        <option value="">Select a role</option>
                        {staffRoleOptions
                          .filter((role) => !(selectedStaff.roles || []).includes(role))
                          .map((role) => (
                            <option key={role} value={role}>
                              {schoolRoleLabels[role]}
                            </option>
                          ))}
                      </select>

                      <button
                        type="button"
                        onClick={() => handleRoleManagement('add')}
                        disabled={roleSaving || !roleToAdd}
                      >
                        {roleSaving ? 'Saving...' : 'Add role'}
                      </button>
                    </div>
                  </div>

                  <div className="staff-role-form">
                    <label htmlFor="staff-current-role">Change an existing role</label>

                    <div className="staff-role-controls staff-role-change-controls">
                      <select
                        id="staff-current-role"
                        value={currentRole}
                        onChange={(event) => {
                          setCurrentRole(event.target.value);
                          setReplacementRole('');
                          setRoleError('');
                          setRoleSuccess('');
                        }}
                        disabled={roleSaving}
                      >
                        <option value="">Select current role</option>
                        {(selectedStaff.roles || [])
                          .filter(
                            (role) =>
                              role !== 'school_owner' && role !== 'school_admin'
                          )
                          .map((role) => (
                            <option key={role} value={role}>
                              {schoolRoleLabels[role] || role}
                            </option>
                          ))}
                      </select>

                      <select
                        value={replacementRole}
                        onChange={(event) => {
                          setReplacementRole(event.target.value);
                          setRoleError('');
                          setRoleSuccess('');
                        }}
                        disabled={roleSaving || !currentRole}
                        aria-label="Select replacement role"
                      >
                        <option value="">Select replacement role</option>
                        {staffRoleOptions
                          .filter(
                            (role) =>
                              role !== currentRole &&
                              !(selectedStaff.roles || []).includes(role)
                          )
                          .map((role) => (
                            <option key={role} value={role}>
                              {schoolRoleLabels[role]}
                            </option>
                          ))}
                      </select>

                      <button
                        type="button"
                        onClick={() => handleRoleManagement('change')}
                        disabled={roleSaving || !currentRole || !replacementRole}
                      >
                        {roleSaving ? 'Saving...' : 'Change role'}
                      </button>
                    </div>
                  </div>

                  <div className="staff-role-form">
                    <label htmlFor="staff-remove-role">
                      Remove an existing role
                    </label>

                    <div className="staff-role-controls">
                      <select
                        id="staff-remove-role"
                        value={roleToRemove}
                        onChange={(event) => {
                          setRoleToRemove(event.target.value);
                          setRoleError('');
                          setRoleSuccess('');
                        }}
                        disabled={roleSaving}
                      >
                        <option value="">Select role to remove</option>

                        {(selectedStaff.roles || [])
                          .filter(
                            (role) =>
                              role !== 'school_owner' &&
                              role !== 'school_admin'
                          )
                          .map((role) => (
                            <option key={role} value={role}>
                              {schoolRoleLabels[role] || role}
                            </option>
                          ))}
                      </select>

                      <button
                        type="button"
                        className="staff-cancel-button"
                        onClick={() => handleRoleManagement('remove')}
                        disabled={roleSaving || !roleToRemove}
                      >
                        {roleSaving ? 'Saving...' : 'Remove role'}
                      </button>
                    </div>
                  </div>

                </>
              )}
            </div>
          )}

            <div className="staff-details-actions">
              <button
                type="button"
                className="staff-cancel-button"
                onClick={() => setShowDetails(false)}
              >
                Close
              </button>

              {selectedStaff.status === 'terminated' ? (
                canManageFormerStaff && (
                  <button
                    type="button"
                    className="staff-add-button"
                    onClick={() => handleRestoreStaff(selectedStaff)}
                    disabled={restoringStaffId === selectedStaff.id}
                  >
                    {restoringStaffId === selectedStaff.id
                      ? 'Restoring...'
                      : 'Restore staff'}
                  </button>
                )
              ) : (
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
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default StaffManagementPage;
