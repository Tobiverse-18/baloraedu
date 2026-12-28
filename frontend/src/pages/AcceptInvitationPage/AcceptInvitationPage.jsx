import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  CheckCircle2,
  LoaderCircle,
  MailCheck,
  ShieldCheck,
  XCircle,
} from 'lucide-react';

import AuthLayout from '../../layouts/AuthLayout/AuthLayout';
import { useAuth } from '../../hooks/useAuth';
import invitationService from '../../services/invitationService';
import invitationStorage from '../../services/invitationStorage';

import './AcceptInvitationPage.css';

function AcceptInvitationPage() {
  const navigate = useNavigate();
  const location = useLocation();

  const {
    isAuthenticated,
    loading: authLoading,
    logout,
  } = useAuth();

  const [token, setToken] = useState(() => {
    const urlToken = new URLSearchParams(location.search).get('token');

    return urlToken || invitationStorage.getToken() || '';
  });

  const [submitting, setSubmitting] = useState(false);
  const [switchingAccount, setSwitchingAccount] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  useEffect(() => {
    const urlToken = new URLSearchParams(location.search).get('token');

    if (urlToken) {
      invitationStorage.setToken(urlToken);
      setToken(urlToken);

      navigate('/accept-invitation', { replace: true });
    }
  }, [location.search, navigate]);

  const handleAcceptInvitation = async () => {
    const savedToken = invitationStorage.getToken() || token;

    if (!savedToken) {
      setError(
        'The invitation link is missing its token. Please open the original invitation email.'
      );
      return;
    }

    try {
      setSubmitting(true);
      setError('');

      const data = await invitationService.accept(savedToken);

      invitationStorage.clearToken();
      setToken('');
      setResult(data);
    } catch (err) {
      const responseData = err.response?.data;

      setError(
        responseData?.detail ||
        responseData?.token?.[0] ||
        'We could not accept this invitation. Please check your account and try again.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleSwitchAccount = async () => {
    try {
      setSwitchingAccount(true);
      setError('');

      await logout();
    } catch {
      // logout() clears local authentication tokens in its finally block.
    } finally {
      setSwitchingAccount(false);

      // The invitation token remains in invitationStorage.
      navigate('/login', { replace: true });
    }
  };

  if (authLoading) {
    return (
      <div className="app-loading">
        <p>Loading BaloraEdu...</p>
      </div>
    );
  }

  return (
    <AuthLayout
      title={result ? 'Invitation accepted' : 'You have been invited'}
      subtitle={
        result
          ? 'Your school membership is now active.'
          : 'Accept your invitation to join a school on BaloraEdu.'
      }
    >
      <div className="accept-invitation-content">
        {result ? (
          <>
            <div className="invitation-status-icon success">
              <CheckCircle2 size={32} />
            </div>

            <h3>Welcome to {result.school.name}</h3>

            <p className="invitation-description">
              Your invitation has been accepted successfully.
              You can now access your school workspace.
            </p>

            <div className="invitation-details">
              <div>
                <span>School</span>
                <strong>{result.school.name}</strong>
              </div>

              <div>
                <span>Assigned role</span>
                <strong>
                  {result.membership.role.replaceAll('_', ' ')}
                </strong>
              </div>

              <div>
                <span>Membership status</span>
                <strong>{result.membership.status}</strong>
              </div>
            </div>

            <button
              type="button"
              onClick={() => navigate('/schools', { replace: true })}
            >
              Continue to BaloraEdu
            </button>
          </>
        ) : !token ? (
          <>
            <div className="invitation-status-icon error">
              <XCircle size={32} />
            </div>

            <h3>Invitation link unavailable</h3>

            <p>
              We couldn't find an invitation token.
              Please open the invitation link from your email.
            </p>

            <Link to="/">Go to BaloraEdu</Link>
          </>
        ) : (
          <>
            <div className="invitation-status-icon">
              <MailCheck size={32} />
            </div>

            <h3>Join your school</h3>

            <p>
              You've received an invitation to become a member
              of a school on BaloraEdu.
            </p>

            {error && (
              <div className="invitation-error" role="alert">
                <XCircle size={18} />
                <span>{error}</span>
              </div>
            )}

            {isAuthenticated ? (
              <>
                <button
                  type="button"
                  onClick={handleAcceptInvitation}
                  disabled={submitting || switchingAccount}
                >
                  {submitting ? (
                    <>
                      <LoaderCircle size={18} className="spin" />
                      Accepting invitation...
                    </>
                  ) : (
                    'Accept invitation'
                  )}
                </button>

                <div className="invitation-auth-notice">
                  <ShieldCheck size={19} />
                  <span>
                    Make sure you're signed in with the email
                    address that received this invitation.
                  </span>
                </div>

                <p>
                  Using a different account?
                </p>

                <button
                  type="button"
                  onClick={handleSwitchAccount}
                  disabled={submitting || switchingAccount}
                >
                  {switchingAccount
                    ? 'Signing out...'
                    : 'Sign out and switch account'}
                </button>
              </>
            ) : (
              <>
                <div className="invitation-auth-notice">
                  <ShieldCheck size={19} />
                  <span>
                    Sign in using the email address that received
                    this invitation.
                  </span>
                </div>

                <Link to="/login">
                  Sign in to accept
                </Link>

                <p>
                  New to BaloraEdu?{' '}
                  <Link to="/register">
                    Create an account
                  </Link>
                </p>
              </>
            )}
          </>
        )}
      </div>
    </AuthLayout>
  );
}

export default AcceptInvitationPage;