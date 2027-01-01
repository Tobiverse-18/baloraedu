
import { useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Users,
  UserRound,
  UserPlus,
  Search,
  RotateCcw,
  RefreshCw,
  Eye,
  Edit,
  Mail,
  Phone,
  MapPin,
  X,
  LoaderCircle,
  AlertCircle,
  Trash2,
} from 'lucide-react';

import SchoolContext from '../../context/SchoolContext';
import guardianService from '../../services/guardianService';
import invitationService from '../../services/invitationService';
import schoolService from '../../services/schoolService';

import './ParentsPage.css';

const unwrap = (response) => {
  if (Array.isArray(response)) return response;
  if (Array.isArray(response?.results)) return response.results;
  if (Array.isArray(response?.data)) return response.data;
  return [];
};

const emptyForm = {
  first_name: '',
  last_name: '',
  gender: '',
  email: '',
  phone_number: '',
  alternative_phone_number: '',
  occupation: '',
  address: '',
  is_active: true,
};

const emptyStudentLink = () => ({
  id: null,
  student: '',
  relationship: 'guardian',
  is_primary: false,
  is_emergency_contact: false,
  can_pickup_student: true,
  receives_notifications: true,
});

const relationshipOptions = [
  { value: 'father', label: 'Father' },
  { value: 'mother', label: 'Mother' },
  { value: 'guardian', label: 'Guardian' },
  { value: 'stepfather', label: 'Stepfather' },
  { value: 'stepmother', label: 'Stepmother' },
  { value: 'grandparent', label: 'Grandparent' },
  { value: 'uncle', label: 'Uncle' },
  { value: 'aunt', label: 'Aunt' },
  { value: 'other', label: 'Other' },
];

const invitationRoles = [
  'owner',
  'admin',
  'school_owner',
  'school_admin',
  'it_administrator',
];

function ParentsPage() {
  const navigate = useNavigate();
  const { schoolId: routeSchoolId } = useParams();
  const { selectedSchoolId, selectedRole } = useContext(SchoolContext);

  const schoolId = routeSchoolId || selectedSchoolId;

  const canInviteParents = invitationRoles.includes(
    String(selectedRole || '').toLowerCase()
  );

  const [guardians, setGuardians] = useState([]);
  const [relationships, setRelationships] = useState([]);
  const [invitations, setInvitations] = useState([]);
  const [students, setStudents] = useState([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [unlinkingRelationshipId, setUnlinkingRelationshipId] = useState(null);
  const [updatingStatusGuardianId, setUpdatingStatusGuardianId] = useState(null);

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  const [showForm, setShowForm] = useState(false);
  const [editingGuardian, setEditingGuardian] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [formError, setFormError] = useState('');

  const [studentLinks, setStudentLinks] = useState([]);

  const [selectedGuardian, setSelectedGuardian] = useState(null);

  const loadData = useCallback(async () => {
    if (!schoolId) {
      setError('No school has been selected.');
      setLoading(false);
      return;
    }

    setLoading(true);
    setError('');

    try {
      const [guardianData, relationshipData] = await Promise.all([
        guardianService.list(schoolId),
        guardianService.listRelationships(schoolId),
      ]);

      setGuardians(unwrap(guardianData));
      setRelationships(unwrap(relationshipData));

      try {
        const studentData = await schoolService.getStudents(schoolId);
        setStudents(unwrap(studentData));
      } catch (studentError) {
        console.error('Unable to load students:', studentError);
        setStudents([]);
      }

      if (canInviteParents) {
        try {
          const invitationData = await invitationService.list(schoolId);
          setInvitations(unwrap(invitationData));
        } catch {
          setInvitations([]);
        }
      } else {
        setInvitations([]);
      }
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to load parent records. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  }, [schoolId, canInviteParents]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filteredGuardians = useMemo(() => {
    return guardians.filter((guardian) => {
      const fullName =
        `${guardian.first_name || ''} ${guardian.last_name || ''}`.toLowerCase();

      const query = search.toLowerCase();

      const matchesSearch =
        fullName.includes(query) ||
        (guardian.email || '').toLowerCase().includes(query) ||
        (guardian.phone_number || '').toLowerCase().includes(query);

      const matchesStatus =
        statusFilter === 'all' ||
        (statusFilter === 'active' && guardian.is_active) ||
        (statusFilter === 'inactive' && !guardian.is_active);

      return matchesSearch && matchesStatus;
    });
  }, [guardians, search, statusFilter]);

  const activeCount = guardians.filter((item) => item.is_active).length;
  const inactiveCount = guardians.length - activeCount;

  const getGuardianRelationships = (guardianId) =>
    relationships.filter(
      (relationship) =>
        String(relationship.guardian) === String(guardianId)
    );

  const openCreateForm = () => {
    setEditingGuardian(null);
    setForm(emptyForm);
    setStudentLinks([]);
    setFormError('');
    setShowForm(true);
  };

  const openEditForm = (guardian) => {
    setEditingGuardian(guardian);

    setForm({
      first_name: guardian.first_name || '',
      last_name: guardian.last_name || '',
      gender: guardian.gender || '',
      email: guardian.email || '',
      phone_number: guardian.phone_number || '',
      alternative_phone_number: guardian.alternative_phone_number || '',
      occupation: guardian.occupation || '',
      address: guardian.address || '',
      is_active: guardian.is_active,
    });

    const existingLinks = getGuardianRelationships(guardian.id).map(
      (relationship) => ({
        id: relationship.id,
        student: String(
          relationship.student ?? relationship.student_id ?? ''
        ),
        relationship: relationship.relationship || 'guardian',
        is_primary: Boolean(relationship.is_primary),
        is_emergency_contact: Boolean(relationship.is_emergency_contact),
        can_pickup_student: Boolean(relationship.can_pickup_student),
        receives_notifications: Boolean(relationship.receives_notifications),
      })
    );

    setStudentLinks(existingLinks);
    setFormError('');
    setShowForm(true);
  };

  const closeForm = () => {
    setShowForm(false);
    setEditingGuardian(null);
    setForm(emptyForm);
    setStudentLinks([]);
    setFormError('');
  };

  const handleFormChange = (event) => {
    const { name, value, type, checked } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: type === 'checkbox' ? checked : value,
    }));
  };

  const addStudentLink = () => {
    setStudentLinks((previous) => [
      ...previous,
      emptyStudentLink(),
    ]);
  };

  const removeStudentLink = async (index) => {
    const link = studentLinks[index];

    if (!link) return;

    // New links have not been saved to the database yet.
    if (!link.id) {
      setStudentLinks((previous) =>
        previous.filter((_, currentIndex) => currentIndex !== index)
      );
      return;
    }

    const student = students.find(
      (item) => String(item.id) === String(link.student)
    );

    const studentName = student?.full_name ||
      `${student?.first_name || ''} ${student?.last_name || ''}`.trim() ||
      'this student';

    const confirmed = window.confirm(
      `Are you sure you want to unlink ${studentName} from this parent? This will not delete either record.`
    );

    if (!confirmed) return;

    setUnlinkingRelationshipId(link.id);
    setFormError('');
    setError('');
    setSuccess('');

    try {
      await guardianService.deleteRelationship(schoolId, link.id);

      setStudentLinks((previous) =>
        previous.filter((item) => String(item.id) !== String(link.id))
      );

      setRelationships((previous) =>
        previous.filter((item) => String(item.id) !== String(link.id))
      );

      setSuccess(`${studentName} has been unlinked successfully.`);
    } catch (err) {
      setFormError(
        err.response?.data?.detail ||
        'Unable to unlink this student. Please try again.'
      );
    } finally {
      setUnlinkingRelationshipId(null);
    }
  };

  const updateStudentLink = (index, field, value) => {
    setStudentLinks((previous) =>
      previous.map((link, currentIndex) =>
        currentIndex === index
          ? { ...link, [field]: value }
          : link
      )
    );
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    setSaving(true);
    setFormError('');
    setSuccess('');
    setError('');

    const payload = {
      ...form,
      email: form.email.trim(),
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      phone_number: form.phone_number.trim(),
      alternative_phone_number: form.alternative_phone_number.trim(),
      occupation: form.occupation.trim(),
      address: form.address.trim(),
    };

    const linksToSave = editingGuardian
      ? studentLinks.filter((link) => link.student)
      : [];

    const selectedStudentIds = linksToSave.map((link) => link.student);

    if (new Set(selectedStudentIds).size !== selectedStudentIds.length) {
      setFormError('You have selected the same student more than once.');
      setSaving(false);
      return;
    }

    try {
      if (editingGuardian) {
        await guardianService.update(
          schoolId,
          editingGuardian.id,
          payload
        );

        const failedLinks = [];

        for (const link of linksToSave) {
          const relationshipPayload = {
            student: link.student,
            guardian: editingGuardian.id,
            relationship: link.relationship,
            is_primary: link.is_primary,
            is_emergency_contact: link.is_emergency_contact,
            can_pickup_student: link.can_pickup_student,
            receives_notifications: link.receives_notifications,
          };

          try {
            if (link.id) {
              await guardianService.updateRelationship(
                schoolId,
                link.id,
                relationshipPayload
              );
            } else {
              await guardianService.createRelationship(
                schoolId,
                relationshipPayload
              );
            }
          } catch (err) {
            const student = students.find(
              (item) => String(item.id) === String(link.student)
            );

            const detail =
              err.response?.data?.detail ||
              Object.values(err.response?.data || {}).flat().join(' ') ||
              'Unable to save this student relationship.';

            failedLinks.push(
              `${student?.full_name || 'Selected student'}: ${detail}`
            );
          }
        }

        closeForm();
        await loadData();

        if (failedLinks.length) {
          setSuccess('Parent record updated.');
          setError(
            `Some student relationships could not be saved: ${failedLinks.join('; ')}`
          );
        } else {
          setSuccess('Parent record and student relationships updated successfully.');
        }

        return;
      }

      await guardianService.create(schoolId, payload);

      closeForm();
      await loadData();
      setSuccess('Parent record created successfully.');
    } catch (err) {
      const data = err.response?.data;

      const message =
        data?.detail ||
        Object.values(data || {}).flat().join(' ') ||
        'Unable to save this parent record.';

      setFormError(message);
    } finally {
      setSaving(false);
    }
  };

  const getGuardianInvitation = (guardianId) =>
    invitations.find(
      (invitation) =>
        String(invitation.guardian_id) === String(guardianId) &&
        ['pending', 'accepted'].includes(invitation.status)
    );

  const sendInvitation = async (guardian) => {
    if (!guardian.email) {
      setError('Add an email address to this parent before inviting them.');
      return;
    }

    if (!guardian.is_active) {
      setError('Activate this parent record before sending an invitation.');
      return;
    }

    const existing = getGuardianInvitation(guardian.id);

    if (existing) {
      setError(
        existing.status === 'accepted'
          ? 'This parent invitation has already been accepted.'
          : 'This parent already has a pending invitation.'
      );
      return;
    }

    setError('');
    setSuccess('');

    try {
      await invitationService.create(schoolId, {
        email: guardian.email,
        role: 'parent',
        guardian_id: guardian.id,
      });

      setSuccess(`Parent portal invitation sent to ${guardian.email}.`);
      await loadData();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to send the parent invitation.'
      );
    }
  };

  const revokeInvitation = async (invitation) => {
    if (!window.confirm('Are you sure you want to revoke this invitation?')) {
      return;
    }

    try {
      await invitationService.revoke(schoolId, invitation.id);
      setSuccess('Invitation revoked successfully.');
      await loadData();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to revoke this invitation.'
      );
    }
  };

  const handleGuardianStatusChange = async (guardian, isActive) => {
    const parentName =
      `${guardian.first_name || ''} ${guardian.last_name || ''}`.trim();

    const action = isActive ? 'restore' : 'delete';

    const confirmed = window.confirm(
      isActive
        ? `Restore ${parentName}'s parent record? Their parent portal access will also be restored if it was suspended during deactivation.`
        : `Delete ${parentName}'s parent record? This will deactivate the record and suspend their parent portal access. Their student relationships and historical records will be retained.`
    );

    if (!confirmed) return;

    setUpdatingStatusGuardianId(guardian.id);
    setError('');
    setSuccess('');

    try {
      await guardianService.update(schoolId, guardian.id, {
        is_active: isActive,
      });

      setGuardians((previous) =>
        previous.map((item) =>
          String(item.id) === String(guardian.id)
            ? { ...item, is_active: isActive }
            : item
        )
      );

      setSelectedGuardian((previous) =>
        previous && String(previous.id) === String(guardian.id)
          ? { ...previous, is_active: isActive }
          : previous
      );

      setSuccess(
        isActive
          ? `${parentName} has been restored successfully.`
          : `${parentName} has been deactivated successfully.`
      );

      // Refresh the records to ensure the directory reflects the backend.
      await loadData();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        `Unable to ${action} this parent record. Please try again.`
      );
    } finally {
      setUpdatingStatusGuardianId(null);
    }
  };

  const getInitials = (guardian) =>
    `${guardian.first_name?.[0] || ''}${guardian.last_name?.[0] || ''}`.toUpperCase();

  return (
    <div className="parents-page">
      <header className="parents-header">
        <button
          className="parents-back-button"
          onClick={() => navigate(`/schools/${schoolId}`)}
        >
          <ArrowLeft size={16} />
          Back to overview
        </button>

        <div className="parents-header-main">
          <div>
            <span className="parents-eyebrow">SCHOOL MANAGEMENT</span>
            <h1>Parent Management</h1>
            <p>Manage parent records and their relationships with students.</p>
          </div>

          <button
            className="parents-add-button"
            onClick={openCreateForm}
          >
            <UserPlus size={17} />
            Add Parent
          </button>
        </div>
      </header>

      {error && (
        <div className="parents-message parents-error">
          <AlertCircle size={17} />
          <span>{error}</span>
          <button onClick={() => setError('')}>
            <X size={15} />
          </button>
        </div>
      )}

      {success && (
        <div className="parents-message parents-success">
          <span>{success}</span>
          <button onClick={() => setSuccess('')}>
            <X size={15} />
          </button>
        </div>
      )}

      <section className="parents-stat-grid">
        <div className="parents-stat-card">
          <div className="parents-stat-icon purple">
            <Users size={22} />
          </div>
          <div>
            <span>Total Parents</span>
            <strong>{guardians.length}</strong>
          </div>
        </div>

        <div className="parents-stat-card">
          <div className="parents-stat-icon green">
            <UserRound size={22} />
          </div>
          <div>
            <span>Active Parents</span>
            <strong>{activeCount}</strong>
          </div>
        </div>

        <div className="parents-stat-card">
          <div className="parents-stat-icon orange">
            <Users size={22} />
          </div>
          <div>
            <span>Inactive Parents</span>
            <strong>{inactiveCount}</strong>
          </div>
        </div>

        <div className="parents-stat-card">
          <div className="parents-stat-icon blue">
            <UserPlus size={22} />
          </div>
          <div>
            <span>Student Relationships</span>
            <strong>{relationships.length}</strong>
          </div>
        </div>
      </section>

      <section className="parents-directory-panel">
        <div className="parents-panel-heading">
          <div>
            <h2>Parent Directory</h2>
            <p>All parent and guardian records registered in this school.</p>
          </div>

          <button
            className="parents-refresh-button"
            onClick={loadData}
            disabled={loading}
            title="Refresh records"
          >
            <RefreshCw size={17} />
          </button>
        </div>

        <div className="parents-toolbar">
          <div className="parents-search">
            <Search size={17} />
            <input
              type="text"
              placeholder="Search by name, email or phone..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <div className="parents-status-tabs">
            <button
              type="button"
              className={statusFilter === 'all' ? 'active' : ''}
              onClick={() => setStatusFilter('all')}
            >
              All Parents
              <span>{guardians.length}</span>
            </button>

            <button
              type="button"
              className={statusFilter === 'active' ? 'active' : ''}
              onClick={() => setStatusFilter('active')}
            >
              Active Parents
              <span>{activeCount}</span>
            </button>

            <button
              type="button"
              className={statusFilter === 'inactive' ? 'active' : ''}
              onClick={() => setStatusFilter('inactive')}
            >
              Former Parents
              <span>{inactiveCount}</span>
            </button>
          </div>
        </div>

        {loading ? (
          <div className="parents-loading">
            <LoaderCircle className="parents-spinner" size={27} />
            <span>Loading parent records...</span>
          </div>
        ) : filteredGuardians.length === 0 ? (
          <div className="parents-empty">
            <div className="parents-empty-icon">
              <Users size={27} />
            </div>

            <h3>
              {guardians.length
                ? statusFilter === 'inactive'
                  ? 'No former parents'
                  : statusFilter === 'active'
                    ? 'No active parents'
                    : 'No matching parents'
                : 'No parent records yet'}
            </h3>

            <p>
              {statusFilter === 'inactive'
                ? 'Deactivated parent records will appear here and can be restored.'
                : statusFilter === 'active'
                  ? 'There are currently no active parent records.'
                  : guardians.length
                    ? 'Try changing your search or selecting another parent category.'
                    : 'Create a parent record to start linking guardians to students.'}
            </p>
            {guardians.length === 0 && (
              <button
                className="parents-add-button"
                onClick={openCreateForm}
              >
                <UserPlus size={16} />
                Add First Parent
              </button>
            )}
          </div>
        ) : (
          <div className="parents-table-wrapper">
            <table className="parents-table">
              <thead>
                <tr>
                  <th>Parent</th>
                  <th>Phone Number</th>
                  <th>Children</th>
                  <th>Portal Invitation</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {filteredGuardians.map((guardian) => {
                  const linkedChildren = getGuardianRelationships(guardian.id);
                  const invitation = getGuardianInvitation(guardian.id);

                  return (
                    <tr key={guardian.id}>
                      <td>
                        <div className="parents-name-cell">
                          <div className="parents-avatar">
                            {getInitials(guardian)}
                          </div>

                          <div>
                            <strong>
                              {guardian.first_name} {guardian.last_name}
                            </strong>
                            <span>
                              {guardian.email || 'No email address'}
                            </span>
                          </div>
                        </div>
                      </td>

                      <td>{guardian.phone_number || '—'}</td>
                      <td>{linkedChildren.length}</td>

                      <td>
                        {invitation ? (
                          <span
                            className={`parents-invitation ${invitation.status}`}
                          >
                            {invitation.status}
                          </span>
                        ) : (
                          <span className="parents-muted">Not invited</span>
                        )}
                      </td>

                      <td>
                        <span
                          className={`parents-status ${
                            guardian.is_active ? 'active' : 'inactive'
                          }`}
                        >
                          {guardian.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </td>

                      <td>
                        <div className="parents-row-actions">
                          <button
                            className="parents-view-button"
                            onClick={() => setSelectedGuardian(guardian)}
                          >
                            <Eye size={15} />
                            View
                          </button>

                          <button
                            className="parents-edit-button"
                            onClick={() => openEditForm(guardian)}
                            title="Edit parent"
                            disabled={updatingStatusGuardianId === guardian.id}
                          >
                            <Edit size={15} />
                          </button>

                          {guardian.is_active ? (
                            <button
                              className="parents-delete-button"
                              onClick={() => handleGuardianStatusChange(guardian, false)}
                              title="Delete parent record"
                              disabled={updatingStatusGuardianId === guardian.id}
                            >
                              {updatingStatusGuardianId === guardian.id ? (
                                <LoaderCircle size={15} className="parents-spinner" />
                              ) : (
                                <Trash2 size={15} />
                              )}
                              <span>Delete</span>
                            </button>
                          ) : (
                            <button
                              className="parents-restore-button"
                              onClick={() => handleGuardianStatusChange(guardian, true)}
                              title="Restore parent record"
                              disabled={updatingStatusGuardianId === guardian.id}
                            >
                              {updatingStatusGuardianId === guardian.id ? (
                                <LoaderCircle size={15} className="parents-spinner" />
                              ) : (
                                <RotateCcw size={15} />
                              )}
                              <span>Restore</span>
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {!loading && filteredGuardians.length > 0 && (
          <div className="parents-table-footer">
            Showing {filteredGuardians.length} of {guardians.length} parent records
          </div>
        )}
      </section>

      {showForm && (
        <div
          className="parents-modal-overlay"
          onClick={closeForm}
        >
          <div
            className="parents-modal"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="parents-modal-heading">
              <div>
                <span>PARENT RECORD</span>
                <h2>{editingGuardian ? 'Edit Parent' : 'Add Parent'}</h2>
                <p>
                  {editingGuardian
                    ? 'Update parent information and manage linked students.'
                    : 'Enter the parent’s contact and personal information.'}
                </p>
              </div>

              <button type="button" onClick={closeForm}>
                <X size={19} />
              </button>
            </div>

            {formError && (
              <div className="parents-form-error">
                <AlertCircle size={16} />
                {formError}
              </div>
            )}

            <form onSubmit={handleSubmit}>
              <div className="parents-form-grid">
                <label>
                  First Name *
                  <input
                    name="first_name"
                    value={form.first_name}
                    onChange={handleFormChange}
                    required
                  />
                </label>

                <label>
                  Last Name *
                  <input
                    name="last_name"
                    value={form.last_name}
                    onChange={handleFormChange}
                    required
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
                  Email Address
                  <input
                    type="email"
                    name="email"
                    value={form.email}
                    onChange={handleFormChange}
                  />
                </label>

                <label>
                  Phone Number *
                  <input
                    name="phone_number"
                    value={form.phone_number}
                    onChange={handleFormChange}
                    required
                  />
                </label>

                <label>
                  Alternative Phone
                  <input
                    name="alternative_phone_number"
                    value={form.alternative_phone_number}
                    onChange={handleFormChange}
                  />
                </label>

                <label>
                  Occupation
                  <input
                    name="occupation"
                    value={form.occupation}
                    onChange={handleFormChange}
                  />
                </label>

                <label className="parents-form-full">
                  Address
                  <textarea
                    name="address"
                    rows="3"
                    value={form.address}
                    onChange={handleFormChange}
                  />
                </label>

                {editingGuardian && (
                  <>
                    <label className="parents-checkbox-label parents-form-full">
                      <input
                        type="checkbox"
                        name="is_active"
                        checked={form.is_active}
                        onChange={handleFormChange}
                      />
                      Parent record is active
                    </label>

                    <div className="parents-student-link-section parents-form-full">
                      <div className="parents-student-link-heading">
                        <div>
                          <h3>Linked Students</h3>
                          <p>
                            Manage the students associated with this parent.
                            You can add multiple students.
                          </p>
                        </div>

                        <button
                          type="button"
                          className="parents-add-link-button"
                          onClick={addStudentLink}
                        >
                          <UserPlus size={15} />
                          Add Student
                        </button>
                      </div>

                      {studentLinks.map((link, index) => (
                        <div
                          className="parents-student-link-card"
                          key={link.id || `new-${index}`}
                        >
                          <div className="parents-student-link-top">
                            <strong>
                              {link.id ? 'Existing Student Link' : 'New Student Link'}
                            </strong>

                            <button
                              type="button"
                              className="parents-remove-link-button"
                              onClick={() => removeStudentLink(index)}
                              disabled={
                                saving ||
                                unlinkingRelationshipId !== null
                              }
                              title="Unlink student"
                            >
                              {unlinkingRelationshipId === link.id ? (
                                <LoaderCircle size={15} className="parents-spinner" />
                              ) : (
                                <Trash2 size={15} />
                              )}
                            </button>
                          </div>

                          <div className="parents-form-grid">
                            <label>
                              Select Student
                              <select
                                value={link.student}
                                disabled={Boolean(link.id)}
                                onChange={(event) =>
                                  updateStudentLink(
                                    index,
                                    'student',
                                    event.target.value
                                  )
                                }
                                required
                              >
                                <option value="">Choose a student</option>

                                {students.map((student) => {
                                  const alreadySelected = studentLinks.some(
                                    (item, itemIndex) =>
                                      itemIndex !== index &&
                                      String(item.student) === String(student.id)
                                  );

                                  return (
                                    <option
                                      key={student.id}
                                      value={student.id}
                                      disabled={alreadySelected}
                                    >
                                      {student.full_name ||
                                        `${student.first_name || ''} ${student.last_name || ''}`}
                                      {student.admission_number
                                        ? ` (${student.admission_number})`
                                        : ''}
                                    </option>
                                  );
                                })}
                              </select>
                            </label>

                            <label>
                              Relationship
                              <select
                                value={link.relationship}
                                onChange={(event) =>
                                  updateStudentLink(
                                    index,
                                    'relationship',
                                    event.target.value
                                  )
                                }
                              >
                                {relationshipOptions.map((option) => (
                                  <option
                                    key={option.value}
                                    value={option.value}
                                  >
                                    {option.label}
                                  </option>
                                ))}
                              </select>
                            </label>
                          </div>

                          <div className="parents-link-options">
                            <label>
                              <input
                                type="checkbox"
                                checked={link.is_primary}
                                onChange={(event) =>
                                  updateStudentLink(
                                    index,
                                    'is_primary',
                                    event.target.checked
                                  )
                                }
                              />
                              Primary guardian
                            </label>

                            <label>
                              <input
                                type="checkbox"
                                checked={link.is_emergency_contact}
                                onChange={(event) =>
                                  updateStudentLink(
                                    index,
                                    'is_emergency_contact',
                                    event.target.checked
                                  )
                                }
                              />
                              Emergency contact
                            </label>

                            <label>
                              <input
                                type="checkbox"
                                checked={link.can_pickup_student}
                                onChange={(event) =>
                                  updateStudentLink(
                                    index,
                                    'can_pickup_student',
                                    event.target.checked
                                  )
                                }
                              />
                              Can pick up student
                            </label>

                            <label>
                              <input
                                type="checkbox"
                                checked={link.receives_notifications}
                                onChange={(event) =>
                                  updateStudentLink(
                                    index,
                                    'receives_notifications',
                                    event.target.checked
                                  )
                                }
                              />
                              Receives notifications
                            </label>
                          </div>
                        </div>
                      ))}

                      {studentLinks.length === 0 && (
                        <p className="parents-no-students">
                          No students are linked to this parent yet. Use Add Student to link one.
                        </p>
                      )}

                      {students.length === 0 && (
                        <p className="parents-no-students">
                          No students are currently available to link.
                        </p>
                      )}
                    </div>
                  </>
                )}
              </div>

              <div className="parents-form-actions">
                <button
                  type="button"
                  className="parents-cancel-button"
                  onClick={closeForm}
                  disabled={saving}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="parents-submit-button"
                  disabled={saving}
                >
                  {saving ? (
                    <>
                      <LoaderCircle size={16} className="parents-spinner" />
                      Saving...
                    </>
                  ) : editingGuardian ? (
                    'Save Changes'
                  ) : (
                    'Create Parent'
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {selectedGuardian && (
        <div
          className="parents-modal-overlay"
          onClick={() => setSelectedGuardian(null)}
        >
          <div
            className="parents-details-modal"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="parents-modal-heading">
              <div>
                <span>PARENT PROFILE</span>
                <h2>Parent Details</h2>
              </div>

              <button onClick={() => setSelectedGuardian(null)}>
                <X size={19} />
              </button>
            </div>

            <div className="parents-details-profile">
              <div className="parents-details-avatar">
                {getInitials(selectedGuardian)}
              </div>

              <div>
                <h3>
                  {selectedGuardian.first_name} {selectedGuardian.last_name}
                </h3>
                <span>
                  {selectedGuardian.occupation || 'Parent / Guardian'}
                </span>

                <span
                  className={`parents-status ${
                    selectedGuardian.is_active ? 'active' : 'inactive'
                  }`}
                >
                  {selectedGuardian.is_active ? 'Active Parent' : 'Former Parent'}
                </span>
              </div>
            </div>

            <div className="parents-details-grid">
              <div>
                <span>Email Address</span>
                <strong>
                  <Mail size={15} />
                  {selectedGuardian.email || 'Not provided'}
                </strong>
              </div>

              <div>
                <span>Phone Number</span>
                <strong>
                  <Phone size={15} />
                  {selectedGuardian.phone_number || 'Not provided'}
                </strong>
              </div>

              <div>
                <span>Alternative Phone</span>
                <strong>
                  {selectedGuardian.alternative_phone_number || 'Not provided'}
                </strong>
              </div>

              <div>
                <span>Gender</span>
                <strong>
                  {selectedGuardian.gender || 'Not specified'}
                </strong>
              </div>

              <div className="parents-details-full">
                <span>Address</span>
                <strong>
                  <MapPin size={15} />
                  {selectedGuardian.address || 'Not provided'}
                </strong>
              </div>
            </div>

            <div className="parents-linked-section">
              <h3>Linked Students</h3>

              {getGuardianRelationships(selectedGuardian.id).length === 0 ? (
                <p>No students are linked to this parent yet.</p>
              ) : (
                getGuardianRelationships(selectedGuardian.id).map((relationship) => (
                  <div
                    className="parents-linked-student"
                    key={relationship.id}
                  >
                    <div>
                      <strong>
                        {relationship.student_name || 'Student'}
                      </strong>
                      <span>
                        {relationshipOptions.find(
                          (option) => option.value === relationship.relationship
                        )?.label || relationship.relationship}
                      </span>
                    </div>

                    {relationship.is_primary && (
                      <span className="parents-primary-label">
                        Primary
                      </span>
                    )}
                  </div>
                ))
              )}
            </div>

            <div className="parents-details-actions">
              <button
                className="parents-cancel-button"
                onClick={() => setSelectedGuardian(null)}
              >
                Close
              </button>

              <button
                className="parents-submit-button"
                onClick={() => {
                  const guardian = selectedGuardian;
                  setSelectedGuardian(null);
                  openEditForm(guardian);
                }}
              >
                <Edit size={15} />
                Edit Parent
              </button>

              <button
                className={
                  selectedGuardian.is_active
                    ? 'parents-delete-button'
                    : 'parents-restore-button'
                }
                disabled={updatingStatusGuardianId === selectedGuardian.id}
                onClick={() =>
                  handleGuardianStatusChange(
                    selectedGuardian,
                    !selectedGuardian.is_active
                  )
                }
              >
                {updatingStatusGuardianId === selectedGuardian.id ? (
                  <LoaderCircle size={15} className="parents-spinner" />
                ) : selectedGuardian.is_active ? (
                  <Trash2 size={15} />
                ) : (
                  <RotateCcw size={15} />
                )}

                {selectedGuardian.is_active ? 'Delete Parent' : 'Restore Parent'}
              </button>

              {canInviteParents && (
                <button
                  className="parents-submit-button"
                  disabled={
                    !selectedGuardian.email ||
                    !selectedGuardian.is_active ||
                    Boolean(getGuardianInvitation(selectedGuardian.id))
                  }
                  onClick={() => sendInvitation(selectedGuardian)}
                >
                  <Mail size={15} />
                  Send Portal Invitation
                </button>
              )}
            </div>

            {canInviteParents && (
              <div className="parents-invitation-management">
                {(() => {
                  const invitation = getGuardianInvitation(selectedGuardian.id);

                  if (!invitation) {
                    return <p>No active or accepted portal invitation found.</p>;
                  }

                  return (
                    <div>
                      <span>
                        Invitation status: <strong>{invitation.status}</strong>
                      </span>

                      {invitation.status === 'pending' && (
                        <button
                          className="parents-revoke-button"
                          onClick={() => revokeInvitation(invitation)}
                        >
                          Revoke invitation
                        </button>
                      )}
                    </div>
                  );
                })()}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default ParentsPage;
