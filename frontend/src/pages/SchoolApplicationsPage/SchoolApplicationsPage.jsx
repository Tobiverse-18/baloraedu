import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  ArrowLeft,
  ClipboardCheck,
  Clock3,
  LoaderCircle,
  Mail,
  RefreshCw,
  UserRound,
  XCircle,
} from 'lucide-react';

import applicationService from '../../services/applicationService';
import './SchoolApplicationsPage.css';

const FILTERS = [
  { value: 'pending', label: 'Pending' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'all', label: 'All applications' },
];

const ROLE_LABELS = {
  principal: 'Principal',
  headmaster: 'Headmaster',
  headmistress: 'Headmistress',
  head_of_school: 'Head of School',
  vice_principal: 'Vice Principal',
  it_administrator: 'IT Administrator',
  accountant: 'Accountant',
  teacher: 'Teacher',
  staff: 'Staff',
  parent: 'Parent',
  student: 'Student',
};

function getErrorMessage(error) {
  const data = error.response?.data;

  if (typeof data?.detail === 'string') {
    return data.detail;
  }

  if (typeof data?.message === 'string') {
    return data.message;
  }

  if (typeof data === 'string') {
    return data;
  }

  if (data && typeof data === 'object') {
    for (const value of Object.values(data)) {
      if (typeof value === 'string') {
        return value;
      }

      if (Array.isArray(value) && typeof value[0] === 'string') {
        return value[0];
      }
    }
  }

  if (error.response?.status === 403) {
    return 'You do not have permission to review applications. Only school owners and school admins can perform this action.';
  }

  if (error.response?.status === 404) {
    return 'The requested school or application could not be found.';
  }

  return 'Something went wrong. Please try again.';
}

function formatDate(value) {
  if (!value) return 'Date unavailable';

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return 'Date unavailable';
  }

  return date.toLocaleString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

function getApplicantName(applicant) {
  const name = [
    applicant?.first_name,
    applicant?.last_name,
  ]
    .filter(Boolean)
    .join(' ')
    .trim();

  return name || applicant?.email || 'Unknown applicant';
}

function getApplicationsArray(response) {
  if (Array.isArray(response)) return response;
  if (Array.isArray(response?.results)) return response.results;
  if (Array.isArray(response?.data)) return response.data;
  if (Array.isArray(response?.data?.results)) {
    return response.data.results;
  }

  return [];
}

function ApplicationCard({
  application,
  busy,
  onReview,
}) {
  const [reviewNote, setReviewNote] = useState('');

  const isPending = application.status === 'pending';

  const statusLabel = {
    pending: 'Pending review',
    approved: 'Approved',
    rejected: 'Rejected',
    withdrawn: 'Withdrawn',
  }[application.status] || application.status;

  const statusIcon = {
    pending: <Clock3 size={15} />,
    approved: <CheckCircle2 size={15} />,
    rejected: <XCircle size={15} />,
  }[application.status] || <AlertCircle size={15} />;

  const handleReview = (decision) => {
    onReview(application, decision, reviewNote);
  };

  return (
    <article className="school-application-card">
      <div className="school-application-card-top">
        <div className="school-application-applicant">
          <div className="school-application-avatar">
            <UserRound size={21} />
          </div>

          <div>
            <h3>{getApplicantName(application.applicant)}</h3>

            <p className="school-application-email">
              <Mail size={14} />
              {application.applicant?.email || 'No email available'}
            </p>
          </div>
        </div>

        <span className={`school-application-status ${application.status}`}>
          {statusIcon}
          {statusLabel}
        </span>
      </div>

      <div className="school-application-details">
        <div>
          <span>Requested position</span>
          <strong>
            {ROLE_LABELS[application.requested_role] ||
              application.requested_role}
          </strong>
        </div>

        <div>
          <span>Application date</span>
          <strong>{formatDate(application.created_at)}</strong>
        </div>

        {application.reviewed_at && (
          <div>
            <span>Reviewed date</span>
            <strong>{formatDate(application.reviewed_at)}</strong>
          </div>
        )}

        {application.reviewed_by && (
          <div>
            <span>Reviewed by</span>
            <strong>{application.reviewed_by}</strong>
          </div>
        )}
      </div>

      {application.review_note && (
        <div className="school-application-existing-note">
          <span>Review note</span>
          <p>{application.review_note}</p>
        </div>
      )}

      {isPending && (
        <div className="school-application-review">
          <label htmlFor={`review-note-${application.id}`}>
            Review note <span>(optional)</span>
          </label>

          <textarea
            id={`review-note-${application.id}`}
            value={reviewNote}
            onChange={(event) => setReviewNote(event.target.value)}
            placeholder="Add a note about your decision..."
            maxLength={2000}
            rows={3}
            disabled={busy}
          />

          <div className="school-application-review-footer">
            <span>{reviewNote.length}/2000</span>

            <div className="school-application-actions">
              <button
                type="button"
                className="school-application-reject"
                onClick={() => handleReview('reject')}
                disabled={busy}
              >
                <XCircle size={16} />
                Reject
              </button>

              <button
                type="button"
                className="school-application-approve"
                onClick={() => handleReview('approve')}
                disabled={busy}
              >
                {busy ? (
                  <LoaderCircle size={16} className="application-spin" />
                ) : (
                  <CheckCircle2 size={16} />
                )}
                Approve
              </button>
            </div>
          </div>
        </div>
      )}
    </article>
  );
}

function SchoolApplicationsPage() {
  const { schoolId } = useParams();
  const navigate = useNavigate();

  const [applications, setApplications] = useState([]);
  const [activeFilter, setActiveFilter] = useState('pending');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [busyApplicationId, setBusyApplicationId] = useState(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadApplications = useCallback(async (showRefresh = false) => {
    if (showRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }

    setError('');

    try {
      const response =
        await applicationService.getSchoolApplications(schoolId);

      setApplications(getApplicationsArray(response));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadApplications();
  }, [loadApplications]);

  const counts = useMemo(() => {
    return applications.reduce(
      (result, application) => {
        result.all += 1;

        if (result[application.status] !== undefined) {
          result[application.status] += 1;
        }

        return result;
      },
      {
        all: 0,
        pending: 0,
        approved: 0,
        rejected: 0,
      }
    );
  }, [applications]);

  const filteredApplications = useMemo(() => {
    if (activeFilter === 'all') return applications;

    return applications.filter(
      (application) => application.status === activeFilter
    );
  }, [applications, activeFilter]);

  const handleReview = async (application, decision, reviewNote) => {
    const applicantName = getApplicantName(application.applicant);

    const action = decision === 'approve' ? 'approve' : 'reject';

    const confirmed = window.confirm(
      `Are you sure you want to ${action} ${applicantName}'s application for ${ROLE_LABELS[application.requested_role] || application.requested_role}?`
    );

    if (!confirmed) return;

    setBusyApplicationId(application.id);
    setError('');
    setSuccess('');

    try {
      const response = await applicationService.reviewApplication(
        schoolId,
        {
          application_id: application.id,
          decision,
          review_note: reviewNote.trim(),
        }
      );

      setSuccess(
        response.message ||
          `Application ${decision === 'approve' ? 'approved' : 'rejected'} successfully.`
      );

      await loadApplications(true);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setBusyApplicationId(null);
    }
  };

  return (
    <div className="school-applications-page">
      <div className="school-applications-header">

      <button
        type="button"
        className="staff-back-button"
        onClick={() => navigate(`/schools/${schoolId}`)}
      >
        <ArrowLeft size={17} />
        Back to overview
      </button>

        <div>
          <div className="school-applications-heading">
            <ClipboardCheck size={25} />
            <h1>Membership applications</h1>
          </div>

          <p>
            Review and manage requests from people who want to join your school.
          </p>
        </div>

        <button
          type="button"
          className="school-applications-refresh"
          onClick={() => loadApplications(true)}
          disabled={loading || refreshing}
        >
          <RefreshCw
            size={16}
            className={refreshing ? 'application-spin' : ''}
          />
          Refresh
        </button>
      </div>

      {error && (
        <div className="school-applications-alert error">
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="school-applications-alert success">
          <CheckCircle2 size={18} />
          <span>{success}</span>
        </div>
      )}

      <div className="school-applications-summary">
        <div className="school-applications-summary-card">
          <span>Total applications</span>
          <strong>{counts.all}</strong>
        </div>

        <div className="school-applications-summary-card pending">
          <span>Pending</span>
          <strong>{counts.pending}</strong>
        </div>

        <div className="school-applications-summary-card approved">
          <span>Approved</span>
          <strong>{counts.approved}</strong>
        </div>

        <div className="school-applications-summary-card rejected">
          <span>Rejected</span>
          <strong>{counts.rejected}</strong>
        </div>
      </div>

      <div className="school-applications-filters">
        {FILTERS.map((filter) => (
          <button
            type="button"
            key={filter.value}
            className={activeFilter === filter.value ? 'active' : ''}
            onClick={() => setActiveFilter(filter.value)}
          >
            {filter.label}
            <span>{counts[filter.value]}</span>
          </button>
        ))}
      </div>

      {loading ? (
        <div className="school-applications-loading">
          <LoaderCircle size={28} className="application-spin" />
          <p>Loading applications...</p>
        </div>
      ) : filteredApplications.length === 0 ? (
        <div className="school-applications-empty">
          <div>
            <ClipboardCheck size={30} />
          </div>

          <h3>No applications found</h3>

          <p>
            {activeFilter === 'pending'
              ? 'There are currently no pending membership applications.'
              : 'There are no applications in this category yet.'}
          </p>
        </div>
      ) : (
        <div className="school-applications-list">
          {filteredApplications.map((application) => (
            <ApplicationCard
              key={application.id}
              application={application}
              busy={busyApplicationId === application.id}
              onReview={handleReview}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export default SchoolApplicationsPage;