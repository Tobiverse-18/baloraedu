import { useCallback, useEffect, useState } from 'react';
import {
  ClipboardList,
  CalendarDays,
  LoaderCircle,
  AlertCircle,
  RefreshCw,
  Image as ImageIcon,
} from 'lucide-react';

import assignmentService from '../../services/assignmentService';

import './StudentAssignmentsPage.css';

function getArray(response) {
  const payload = response?.data ?? response;

  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.results)) return payload.results;
  if (Array.isArray(payload?.data)) return payload.data;

  return [];
}

function formatDate(dateString) {
  if (!dateString) return 'Date unavailable';

  const date = new Date(dateString);

  if (Number.isNaN(date.getTime())) {
    return 'Date unavailable';
  }

  return date.toLocaleDateString('en-NG', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });
}

function StudentAssignmentsPage({ schoolId }) {
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState('');

  const loadAssignments = useCallback(async () => {
    try {
      setLoading(true);
      setPageError('');

      const response = await assignmentService.getMyAssignments(schoolId);

      setAssignments(getArray(response));
    } catch (error) {
      if (error.response?.status === 403) {
        setPageError(
          'You do not have permission to view these assignments.'
        );
      } else {
        setPageError(
          error.response?.data?.detail ||
          'Unable to load your assignments. Please try again.'
        );
      }
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadAssignments();
  }, [loadAssignments]);

  return (
    <div className="student-assignments-page">
      <div className="student-assignments-heading">
        <div>
          <div className="student-assignments-eyebrow">
            <span />
            YOUR LEARNING SPACE
          </div>

          <h1>My Assignments</h1>

          <p>
            View the assignments your teachers have shared with your class.
          </p>
        </div>

        <div className="student-assignments-heading-icon">
          <ClipboardList size={27} />
        </div>
      </div>

      <div className="student-assignments-summary">
        <div className="student-assignments-summary-icon">
          <ImageIcon size={21} />
        </div>

        <div>
          <strong>
            {assignments.length} {assignments.length === 1 ? 'assignment' : 'assignments'}
          </strong>

          <span>Available to your current class</span>
        </div>
      </div>

      {pageError && (
        <div className="student-assignments-error">
          <AlertCircle size={19} />
          <span>{pageError}</span>

          <button
            type="button"
            onClick={loadAssignments}
            disabled={loading}
          >
            Try again
          </button>
        </div>
      )}

      <div className="student-assignments-list-heading">
        <div>
          <h2>Class assignments</h2>
          <p>Open an assignment image to view it clearly.</p>
        </div>

        <button
          type="button"
          onClick={loadAssignments}
          disabled={loading}
          className="student-assignments-refresh"
          aria-label="Refresh assignments"
          title="Refresh assignments"
        >
          <RefreshCw
            size={17}
            className={loading ? 'student-assignment-spin' : ''}
          />
        </button>
      </div>

      {loading ? (
        <div className="student-assignments-state">
          <LoaderCircle
            size={30}
            className="student-assignment-spin"
          />
          <p>Loading your assignments...</p>
        </div>
      ) : pageError ? null : assignments.length === 0 ? (
        <div className="student-assignments-state">
          <div className="student-assignments-empty-icon">
            <ClipboardList size={29} />
          </div>

          <h3>No assignments available</h3>

          <p>
            Your teachers have not uploaded any assignments for your
            current class yet. Check back later.
          </p>
        </div>
      ) : (
        <div className="student-assignments-grid">
          {assignments.map((assignment) => (
            <article
              className="student-assignment-card"
              key={assignment.id}
            >
              <a
                href={assignment.image}
                target="_blank"
                rel="noreferrer"
                className="student-assignment-image"
                aria-label={`Open assignment for ${assignment.class_level_name}`}
              >
                <img
                  src={assignment.image}
                  alt={`Assignment for ${assignment.class_level_name}`}
                  loading="lazy"
                />
              </a>

              <div className="student-assignment-details">
                <div>
                  <span className="student-assignment-label">
                    CLASS LEVEL
                  </span>

                  <h3>
                    {assignment.class_level_name || 'My class'}
                  </h3>
                </div>

                <div className="student-assignment-date">
                  <CalendarDays size={16} />
                  <span>{formatDate(assignment.created_at)}</span>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

export default StudentAssignmentsPage;