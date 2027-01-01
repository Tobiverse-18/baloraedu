import {
  Users,
  UserRound,
  GraduationCap,
  Hash,
  Heart,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react';

import { useParentChild } from '../../context/ParentChildContext';

import './MyChildrenPage.css';

function formatLabel(value) {
  if (!value) return 'Not specified';

  return String(value)
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function getStudentName(student) {
  return (
    student.full_name ||
    [
      student.first_name,
      student.middle_name,
      student.last_name,
    ]
      .filter(Boolean)
      .join(' ') ||
    'Unnamed Student'
  );
}

function getClassName(student) {
  const currentClass = student.current_class;

  if (!currentClass) return 'Not assigned';

  if (typeof currentClass === 'string') {
    return currentClass;
  }

  return (
    currentClass.name ||
    currentClass.class_name ||
    currentClass.label ||
    'Not assigned'
  );
}

function MyChildrenPage() {
  const {
    children: students,
    selectedChild,
    selectedChildId,
    selectChild,
    getChildRelationship,
    loading,
    error,
    refreshChildren,
  } = useParentChild();

  if (loading) {
    return (
      <div className="my-children-loading">
        <RefreshCw size={25} className="my-children-spinner" />
        <p>Loading your children's information...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="my-children-state">
        <AlertCircle size={35} />
        <h3>Unable to load your children</h3>
        <p>{error}</p>

        <button type="button" onClick={refreshChildren}>
          <RefreshCw size={16} />
          Try again
        </button>
      </div>
    );
  }

  if (!students.length) {
    return (
      <div className="my-children-page">
        <div className="my-children-header">
          <div>
            <span className="my-children-eyebrow">FAMILY INFORMATION</span>
            <h1>My Children</h1>
            <p>View and manage your children's school information.</p>
          </div>
        </div>

        <div className="my-children-empty">
          <div className="my-children-empty-icon">
            <Users size={35} />
          </div>

          <h3>No children linked yet</h3>

          <p>
            There are currently no student records linked to your parent
            account. Please contact your school if you believe this is a
            mistake.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="my-children-page">
      <div className="my-children-header">
        <div>
          <span className="my-children-eyebrow">FAMILY INFORMATION</span>
          <h1>My Children</h1>
          <p>
            View your children's information and select a child to access
            their school activities.
          </p>
        </div>

        <button
          type="button"
          className="my-children-refresh"
          onClick={refreshChildren}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <div className="my-children-summary">
        <div className="my-children-summary-icon">
          <Users size={23} />
        </div>

        <div>
          <span>Linked children</span>
          <strong>{students.length}</strong>
        </div>
      </div>

      {selectedChild && (
        <div className="my-children-selected-notice">
          <CheckCircle2 size={19} />

          <p>
            Currently selected:{' '}
            <strong>{getStudentName(selectedChild)}</strong>
          </p>
        </div>
      )}

      <div className="my-children-section-heading">
        <div>
          <h2>Your children</h2>
          <p>Select a child to view their school information.</p>
        </div>
      </div>

      <div className="my-children-grid">
        {students.map((student) => {
          const relationship = getChildRelationship(student.id);
          const isSelected =
            String(selectedChildId) === String(student.id);

          return (
            <article
              className={`my-child-card ${
                isSelected ? 'my-child-card-selected' : ''
              }`}
              key={student.id}
            >
              <div className="my-child-card-top">
                <div className="my-child-avatar">
                  <UserRound size={27} />
                </div>

                {isSelected && (
                  <span className="my-child-selected-badge">
                    <CheckCircle2 size={14} />
                    Selected
                  </span>
                )}
              </div>

              <div className="my-child-details">
                <h3>{getStudentName(student)}</h3>

                <div className="my-child-info">
                  <div>
                    <Hash size={16} />
                    <span>{student.admission_number || 'No admission number'}</span>
                  </div>

                  <div>
                    <GraduationCap size={17} />
                    <span>{getClassName(student)}</span>
                  </div>

                  <div>
                    <Heart size={16} />
                    <span>
                      {formatLabel(relationship?.relationship)}
                    </span>
                  </div>
                </div>

                <div className="my-child-status">
                  <span className="my-child-status-label">Student status</span>

                  <span
                    className={`my-child-status-value ${
                      String(student.status).toLowerCase() === 'active'
                        ? 'status-active'
                        : 'status-other'
                    }`}
                  >
                    {formatLabel(student.status)}
                  </span>
                </div>
              </div>

              <button
                type="button"
                className={`my-child-select-button ${
                  isSelected ? 'my-child-selected-button' : ''
                }`}
                onClick={() => selectChild(student)}
                disabled={isSelected}
              >
                {isSelected ? (
                  <>
                    <CheckCircle2 size={17} />
                    Currently selected
                  </>
                ) : (
                  'Select child'
                )}
              </button>
            </article>
          );
        })}
      </div>
    </div>
  );
}

export default MyChildrenPage;