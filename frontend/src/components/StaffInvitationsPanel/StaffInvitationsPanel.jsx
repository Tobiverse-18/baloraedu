
import { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock3,
  Mail,
  RefreshCw,
  Send,
  ShieldAlert,
  UserPlus,
  XCircle,
} from 'lucide-react';

import invitationService from '../../services/invitationService';

import './StaffInvitationsPanel.css';

const ROLE_OPTIONS = [
  { value: 'school_admin', label: 'School Admin' },
  { value: 'headmaster', label: 'Headmaster' },
  { value: 'headmistress', label: 'Headmistress' },
  { value: 'head_of_school', label: 'Head of School' },
  { value: 'principal', label: 'Principal' },
  { value: 'vice_principal', label: 'Vice Principal' },
  { value: 'it_administrator', label: 'IT Administrator' },
  { value: 'accountant', label: 'Accountant' },
  { value: 'teacher', label: 'Teacher' },
  { value: 'staff', label: 'Staff' },
  { value: 'parent', label: 'Parent' },
  { value: 'student', label: 'Student' },
];

const STATUS_LABELS = {
  pending: 'Pending',
  accepted: 'Accepted',
  revoked: 'Revoked',
  expired: 'Expired',
};

function getArray(data) {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  if (Array.isArray(data?.data)) return data.data;
  return [];
}

function getErrorMessage(error, fallback) {
  const data = error.response?.data;

  if (typeof data?.detail === 'string') return data.detail;
  if (typeof data?.message === 'string') return data.message;

  if (typeof data?.email?.[0] === 'string') {
    return data.email[0];
  }

  if (typeof data?.role?.[0] === 'string') {
    return data.role[0];
  }

  if (error.response?.status === 403) {
    return 'You do not have permission to manage school invitations.';
  }

  if (error.response?.status === 503) {
    return 'The invitation could not be emailed. Please try again.';
  }

  return fallback;
}

function formatDate(value) {
  if (!value) return '—';

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return '—';

  return new Intl.DateTimeFormat('en-NG', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date);
}

function formatRole(role) {
  return ROLE_OPTIONS.find((item) => item.value === role)?.label
    || role?.replaceAll('_', ' ')
    || '—';
}

function StaffInvitationsPanel({ schoolId }) {
  const [invitations, setInvitations] = useState([]);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState('teacher');

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [revokingId, setRevokingId] = useState(null);

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadInvitations = useCallback(async () => {
    if (!schoolId) {
      setError('A school must be selected before viewing invitations.');
      setLoading(false);
      return;
    }

    try {
      setError('');
      const data = await invitationService.list(schoolId);
      setInvitations(getArray(data));
    } catch (err) {
      setError(
        getErrorMessage(
          err,
          'Unable to load school invitations. Please try again.'
        )
      );
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadInvitations();
  }, [loadInvitations]);

  const handleSubmit = async (event) => {
    event.preventDefault();

    const normalizedEmail = email.trim().toLowerCase();

    if (!normalizedEmail) {
      setError('Enter the email address of the person you want to invite.');
      return;
    }

    try {
      setSaving(true);
      setError('');
      setSuccess('');

      const response = await invitationService.create(schoolId, {
        email: normalizedEmail,
        role,
      });

      setEmail('');
      setSuccess(
        response.message || 'Invitation sent successfully.'
      );

      await loadInvitations();
    } catch (err) {
      setError(
        getErrorMessage(
          err,
          'Unable to send this invitation. Please try again.'
        )
      );
    } finally {
      setSaving(false);
    }
  };

  const handleRevoke = async (invitation) => {
    const confirmed = window.confirm(
      `Are you sure you want to revoke the invitation sent to ${invitation.email}?`
    );

    if (!confirmed) return;

    try {
      setRevokingId(invitation.id);
      setError('');
      setSuccess('');

      const response = await invitationService.revoke(
        schoolId,
        invitation.id
      );

      setSuccess(
        response.message || 'Invitation revoked successfully.'
      );

      await loadInvitations();
    } catch (err) {
      setError(
        getErrorMessage(
          err,
          'Unable to revoke this invitation. Please try again.'
        )
      );
    } finally {
      setRevokingId(null);
    }
  };

  const pendingCount = invitations.filter(
    (item) => item.status === 'pending'
  ).length;

  const acceptedCount = invitations.filter(
    (item) => item.status === 'accepted'
  ).length;

  return (
    <div className="school-invitations">
      <section className="invitation-form-card">
        <div className="invitation-section-heading">
          <div className="invitation-heading-icon">
            <UserPlus size={20} />
          </div>

          <div>
            <h3>Invite a school member</h3>
            <p>
              Send an email invitation to someone you want to add
              to this school.
            </p>
          </div>
        </div>

        {error && (
          <div className="invitation-alert invitation-alert-error" role="alert">
            <ShieldAlert size={18} />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="invitation-alert invitation-alert-success" role="status">
            <CheckCircle2 size={18} />
            <span>{success}</span>
          </div>
        )}

        <form className="invitation-form" onSubmit={handleSubmit}>
          <div className="invitation-field">
            <label htmlFor="invitation-email">Email address</label>
            <input
              id="invitation-email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="Enter email address"
              autoComplete="email"
              required
            />
          </div>

          <div className="invitation-field">
            <label htmlFor="invitation-role">School role</label>
            <select
              id="invitation-role"
              value={role}
              onChange={(event) => setRole(event.target.value)}
              required
            >
              {ROLE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <button
            type="submit"
            className="invitation-send-button"
            disabled={saving || !schoolId}
          >
            {saving ? (
              <>
                <RefreshCw size={17} className="invitation-spin" />
                Sending...
              </>
            ) : (
              <>
                <Send size={17} />
                Send invitation
              </>
            )}
          </button>
        </form>

        <p className="invitation-security-note">
          <ShieldAlert size={15} />
          School Owner and School Admin roles are subject to
          backend permission restrictions.
        </p>
      </section>

      <section className="invitation-list-section">
        <div className="invitation-list-heading">
          <div>
            <h3>School invitations</h3>
            <p>Track invitations sent to members of this school.</p>
          </div>

          <button
            type="button"
            className="invitation-refresh-button"
            onClick={() => {
              setLoading(true);
              loadInvitations();
            }}
            disabled={loading}
            aria-label="Refresh invitations"
          >
            <RefreshCw
              size={17}
              className={loading ? 'invitation-spin' : ''}
            />
            Refresh
          </button>
        </div>

        <div className="invitation-summary">
          <div className="invitation-summary-card">
            <span>Total invitations</span>
            <strong>{invitations.length}</strong>
          </div>

          <div className="invitation-summary-card">
            <span>Pending</span>
            <strong>{pendingCount}</strong>
          </div>

          <div className="invitation-summary-card">
            <span>Accepted</span>
            <strong>{acceptedCount}</strong>
          </div>
        </div>

        {loading ? (
          <div className="invitation-loading">
            <RefreshCw size={20} className="invitation-spin" />
            <span>Loading invitations...</span>
          </div>
        ) : invitations.length === 0 ? (
          <div className="invitation-empty">
            <div className="invitation-empty-icon">
              <Mail size={25} />
            </div>
            <h4>No invitations yet</h4>
            <p>
              Invitations sent to school members will appear here.
            </p>
          </div>
        ) : (
          <div className="invitation-table-wrapper">
            <table className="invitation-table">
              <thead>
                <tr>
                  <th>Email address</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Invited by</th>
                  <th>Date sent</th>
                  <th>Expires</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {invitations.map((invitation) => (
                  <tr key={invitation.id}>
                    <td data-label="Email address">
                      <strong>{invitation.email}</strong>
                    </td>

                    <td data-label="Role">
                      {formatRole(invitation.role)}
                    </td>

                    <td data-label="Status">
                      <span
                        className={`invitation-status invitation-status-${invitation.status}`}
                      >
                        {invitation.status === 'pending' && (
                          <Clock3 size={13} />
                        )}
                        {invitation.status === 'accepted' && (
                          <CheckCircle2 size={13} />
                        )}
                        {['revoked', 'expired'].includes(invitation.status) && (
                          <XCircle size={13} />
                        )}
                        {STATUS_LABELS[invitation.status] || invitation.status}
                      </span>
                    </td>

                    <td data-label="Invited by">
                      {invitation.invited_by || '—'}
                    </td>

                    <td data-label="Date sent">
                      {formatDate(invitation.created_at)}
                    </td>

                    <td data-label="Expires">
                      {formatDate(invitation.expires_at)}
                    </td>

                    <td data-label="Action">
                      {invitation.status === 'pending' ? (
                        <button
                          type="button"
                          className="invitation-revoke-button"
                          onClick={() => handleRevoke(invitation)}
                          disabled={revokingId === invitation.id}
                        >
                          {revokingId === invitation.id
                            ? 'Revoking...'
                            : 'Revoke'}
                        </button>
                      ) : (
                        <span className="invitation-no-action">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

export default StaffInvitationsPanel;
