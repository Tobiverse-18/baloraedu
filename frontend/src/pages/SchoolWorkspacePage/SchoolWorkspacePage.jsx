import { useOutletContext } from 'react-router-dom';
import {
  BookOpen,
  CircleAlert,
  GraduationCap,
} from 'lucide-react';

import DashboardPage from '../DashboardPage/DashboardPage';

function SchoolWorkspacePage() {
  const { school, schoolId } = useOutletContext();

  const schoolStatus = school.status || 'pending';

  const statusLabels = {
    pending: 'Pending approval',
    active: 'Active',
    suspended: 'Suspended',
    archived: 'Archived',
  };

  return (
    <div className="workspace-overview-page">
      <div className="workspace-page-heading">
        <div>
          <div className="workspace-eyebrow">
            <span />
            SCHOOL MANAGEMENT
          </div>

          <h1>School overview</h1>

          <p>
            Welcome to your {school.name} management workspace.
          </p>
        </div>

        <span
          className={`workspace-status-badge workspace-status-${schoolStatus}`}
        >
          <span />
          {statusLabels[schoolStatus] || schoolStatus}
        </span>
      </div>

      {schoolStatus === 'pending' && (
        <section className="workspace-pending-notice">
          <div className="workspace-notice-icon">
            <CircleAlert size={21} />
          </div>

          <div>
            <strong>School approval pending</strong>

            <p>
              Your school registration is awaiting approval.
              You can continue with the setup activities available
              to your account while you wait.
            </p>
          </div>
        </section>
      )}

      {schoolStatus === 'active' && (
        <>
          <section className="workspace-welcome-banner">
            <div className="workspace-banner-icon">
              <GraduationCap size={29} />
            </div>

            <div>
              <span>YOUR SCHOOL WORKSPACE</span>

              <h2>Everything starts here.</h2>

              <p>
                Manage your school's operations from one organised
                workspace.
              </p>
            </div>
          </section>

          <DashboardPage schoolId={schoolId} />
        </>
      )}

      <section className="workspace-section">
        <div className="workspace-section-heading">
          <div>
            <h2>School information</h2>
            <p>Your school's registered information.</p>
          </div>
        </div>

        <div className="workspace-information-grid">
          <div className="workspace-information-item">
            <span>School name</span>
            <strong>{school.name || 'Not provided'}</strong>
          </div>

          <div className="workspace-information-item">
            <span>Email address</span>
            <strong>{school.email || 'Not provided'}</strong>
          </div>

          <div className="workspace-information-item">
            <span>Phone number</span>
            <strong>{school.phone_number || 'Not provided'}</strong>
          </div>

          <div className="workspace-information-item">
            <span>School address</span>
            <strong>{school.address || 'Not provided'}</strong>
          </div>

          <div className="workspace-information-item">
            <span>Website</span>

            <strong>
              {school.website ? (
                <a
                  href={school.website}
                  target="_blank"
                  rel="noreferrer"
                >
                  Visit website
                </a>
              ) : (
                'Not provided'
              )}
            </strong>
          </div>

          <div className="workspace-information-item">
            <span>School timezone</span>
            <strong>{school.timezone || 'Africa/Lagos'}</strong>
          </div>
        </div>
      </section>

      <section className="workspace-section">
        <div className="workspace-section-heading">
          <div>
            <h2>Workspace modules</h2>

            <p>
              Your school's management tools will be organised here.
            </p>
          </div>
        </div>

        <div className="workspace-module-placeholder">
          <div className="workspace-module-placeholder-icon">
            <BookOpen size={25} />
          </div>

          <div>
            <strong>School management modules</strong>

            <p>
              Student records, staff management, academics,
              attendance and finance will be available as their
              respective modules are implemented.
            </p>
          </div>
        </div>
      </section>

      <footer className="workspace-footer">
        <span>
          © {new Date().getFullYear()} BaloraEdu. All rights reserved.
        </span>

        <span>
          Powered by <strong>BaloraEdu</strong>
        </span>
      </footer>
    </div>
  );
}

export default SchoolWorkspacePage;