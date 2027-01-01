import { useEffect, useState } from 'react';
import {
  Link,
  useLocation,
  useNavigate,
  useParams,
  useSearchParams,
} from 'react-router-dom';
import {
  ArrowRight,
  Building2,
  GraduationCap,
  LoaderCircle,
  MailCheck,
  ShieldCheck,
  XCircle,
} from 'lucide-react';

import { useAuth } from '../../hooks/useAuth';
import schoolService, {
  redirectToCanonicalSchoolSlug,
} from '../../services/schoolService';
import invitationStorage from '../../services/invitationStorage';

import './SchoolInvitationPage.css';

function SchoolInvitationPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const { isAuthenticated, loading: authLoading } = useAuth();

  const [school, setSchool] = useState(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState('');

  // Save the invitation token from the URL.
  useEffect(() => {
    const token = searchParams.get('token');

    if (token) {
      invitationStorage.setToken(token);
    }

    if (!token && !invitationStorage.getToken()) {
      setError(
        'This invitation link is missing its token. Please open the original invitation email.'
      );
    }
  }, [searchParams]);

    // Load the school's public information.
    useEffect(() => {
      let mounted = true;

      const loadSchool = async () => {
        try {
          setPageLoading(true);

          const data = await schoolService.getPublicSchool(slug);

          if (mounted) {
            if (
              redirectToCanonicalSchoolSlug(
                data,
                slug,
                location,
                navigate
              )
            ) {
              return;
            }

            setSchool(data);
          }
        } catch (err) {
          if (mounted) {
            setError(
              err.response?.status === 404
                ? 'This school could not be found or is no longer available.'
                : 'Unable to load the school information. Please try again.'
            );
          }
        } finally {
          if (mounted) {
            setPageLoading(false);
          }
        }
      };

      if (slug) {
        loadSchool();
      } else {
        setError('Invalid school invitation link.');
        setPageLoading(false);
      }

      return () => {
        mounted = false;
      };
    }, [
      slug,
      location.pathname,
      location.search,
      location.hash,
      navigate,
    ]);

  // Ensure the invitation token exists before authentication.
  const handleAuthentication = (destination) => {
    if (!invitationStorage.getToken()) {
      setError(
        'Your invitation token is unavailable. Please reopen the original invitation email.'
      );
      return;
    }

    navigate(`/${slug}/invitation/${destination}`);
  };

  // Ensure the invitation token exists before acceptance.
  const handleContinueToAcceptance = () => {
    if (!invitationStorage.getToken()) {
      setError(
        'Your invitation token is unavailable. Please reopen the original invitation email.'
      );
      return;
    }

    navigate('/accept-invitation', { replace: true });
  };

  if (authLoading || pageLoading) {
    return (
      <main className="school-invitation-state">
        <LoaderCircle
          size={32}
          className="school-invitation-spinner"
        />
        <p>Loading your school invitation...</p>
      </main>
    );
  }

  if (error || !school) {
    return (
      <main className="school-invitation-state">
        <div className="school-invitation-error-card">
          <XCircle size={34} />

          <h1>Invitation unavailable</h1>

          <p>{error || 'We could not load this invitation.'}</p>

          <Link to="/">Return to BaloraEdu</Link>
        </div>
      </main>
    );
  }

  return (
    <main className="school-invitation-page">
      <header className="school-invitation-header">
        <Link
          to="/"
          className="school-invitation-platform-brand"
        >
          <GraduationCap size={25} />
          <span>BaloraEdu</span>
        </Link>

        <span className="school-invitation-secure-label">
          <ShieldCheck size={16} />
          Secure invitation
        </span>
      </header>

      <section className="school-invitation-main">
        <div className="school-invitation-school-brand">
          <div className="school-invitation-logo">
            {school.logo ? (
              <img
                src={school.logo}
                alt={`${school.name} logo`}
              />
            ) : (
              <Building2 size={38} />
            )}
          </div>

          <span>INVITATION FROM</span>

          <h1>{school.name}</h1>
        </div>

        <div className="school-invitation-card">
          <div className="school-invitation-icon">
            <MailCheck size={30} />
          </div>

          <span className="school-invitation-eyebrow">
            YOU'RE INVITED
          </span>

          <h2>Become part of our school community</h2>

          <p>
            {school.name} has invited you to join its school
            community on BaloraEdu. Sign in or create an account
            using the email address that received this invitation.
          </p>

          <div className="school-invitation-security-note">
            <ShieldCheck size={19} />

            <span>
              Your invitation is linked to your email address.
              Only the invited recipient can accept it.
            </span>
          </div>

          {isAuthenticated ? (
            <button
              type="button"
              className="school-invitation-primary-button"
              onClick={handleContinueToAcceptance}
            >
              Continue to accept invitation
              <ArrowRight size={18} />
            </button>
          ) : (
            <div className="school-invitation-actions">
              <button
                type="button"
                className="school-invitation-primary-button"
                onClick={() => handleAuthentication('login')}
              >
                Sign in to your account
                <ArrowRight size={18} />
              </button>

              <button
                type="button"
                className="school-invitation-secondary-button"
                onClick={() => handleAuthentication('register')}
              >
                Create a BaloraEdu account
              </button>
            </div>
          )}

          <p className="school-invitation-footer-note">
            Powered by <strong>BaloraEdu</strong>
          </p>
        </div>
      </section>

      <footer className="school-invitation-footer">
        <span>© {new Date().getFullYear()} BaloraEdu</span>

        <span>Designed &amp; Developed by Balora</span>
      </footer>
    </main>
  );
}

export default SchoolInvitationPage;