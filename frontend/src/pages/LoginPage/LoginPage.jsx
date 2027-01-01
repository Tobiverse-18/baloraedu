
import { useEffect, useState } from 'react';
import {
  Link,
  useLocation,
  useNavigate,
  useParams,
} from 'react-router-dom';
import {
  Eye,
  EyeOff,
  ArrowRight,
  LoaderCircle,
  LockKeyhole,
  CheckCircle2,
} from 'lucide-react';

import AuthLayout from '../../layouts/AuthLayout/AuthLayout';
import { getSchoolWorkspacePath } from '../../utils/schoolRoleRouting';
import { useAuth } from '../../hooks/useAuth';
import { useSchool } from '../../hooks/useSchool';

import applicationService from '../../services/applicationService';
import invitationStorage from '../../services/invitationStorage';
import schoolService, {
  redirectToCanonicalSchoolSlug,
} from '../../services/schoolService';

import './LoginPage.css';

function getMembershipList(data) {
  if (Array.isArray(data)) {
    return data;
  }

  if (Array.isArray(data?.results)) {
    return data.results;
  }

  return [];
}

function LoginPage({ schoolMode = false, invitationMode = false }) {
  const navigate = useNavigate();
  const location = useLocation();
  const { slug } = useParams();

  const { login, isAuthenticated, setLogoutRedirect } = useAuth();
  const { selectSchool } = useSchool();

  const successMessage = location.state?.message || '';
  const requestedRole = location.state?.requestedRole || '';

  const [school, setSchool] = useState(null);
  const [schoolLoading, setSchoolLoading] = useState(
    schoolMode || invitationMode
  );
  const [schoolError, setSchoolError] = useState('');

  const [formData, setFormData] = useState({
    email: '',
    password: '',
  });

  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [applicationFailed, setApplicationFailed] = useState(false);

  const [availableMemberships, setAvailableMemberships] = useState([]);
  const [membershipChecking, setMembershipChecking] = useState(false);
  const [restrictedAccess, setRestrictedAccess] = useState(null);

    // Load school information for school login and invitation login.
    useEffect(() => {
      if ((!schoolMode && !invitationMode) || !slug) return;

      let mounted = true;

      const loadSchool = async () => {
        try {
          setSchoolLoading(true);
          setSchoolError('');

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

            if (schoolMode && !data.accepting_applications) {
              setSchoolError(
                'This school is currently not accepting applications.'
              );
            }
          }
        } catch {
          if (mounted) {
            setSchoolError(
              'Unable to load this school. It may no longer be available.'
            );
          }
        } finally {
          if (mounted) {
            setSchoolLoading(false);
          }
        }
      };

      loadSchool();

      return () => {
        mounted = false;
      };
    }, [
      schoolMode,
      invitationMode,
      slug,
      location.pathname,
      location.search,
      location.hash,
      navigate,
    ]);

  // Find the user's accessible memberships at the current school.
  const findSchoolMemberships = async () => {
    const response = await schoolService.getMySchools();
    const memberships = getMembershipList(response);

    return memberships.filter(
      (membership) =>
        membership.school?.slug === slug &&
        membership.status === 'active' &&
        !['suspended', 'archived'].includes(
          membership.school?.status
        )
    );
  };

  // Open the workspace using the selected membership.
  const openSchoolWorkspace = (membership) => {
    const schoolId = membership.school.id;

    selectSchool(schoolId, membership.role);

    const destination = getSchoolWorkspacePath(
      schoolId,
      membership.role
    );

    navigate(destination, { replace: true });
  };

  // Check whether the user has a restricted employee or school membership.
  const getSchoolAccessRestriction = async () => {
    if (!school?.id) return null;

    const result = await schoolService.getMySchoolAccessStatus(
      school.id
    );

    return result?.restricted ? result : null;
  };

  // Handle visitors who are already authenticated.
  useEffect(() => {
    if (
      schoolLoading ||
      !isAuthenticated ||
      loading ||
      applicationFailed ||
      restrictedAccess
    ) {
      return;
    }

    if (invitationMode) {
      if (invitationStorage.getToken()) {
        navigate('/accept-invitation', { replace: true });
      }

      return;
    }

    if (!schoolMode || !school) return;

    setLogoutRedirect(`/${slug}`);

    let mounted = true;

    const resolveExistingMembership = async () => {
      try {
        setMembershipChecking(true);
        setError('');

        const memberships = await findSchoolMemberships();

        if (!mounted) return;

        if (memberships.length === 1) {
          openSchoolWorkspace(memberships[0]);
          return;
        }

        if (memberships.length > 1) {
          setAvailableMemberships(memberships);
          return;
        }

        // No accessible membership was found.
        // Check whether the user has a restricted employee relationship.
        const restriction = await getSchoolAccessRestriction();

        if (!mounted) return;

        if (restriction) {
          setRestrictedAccess(restriction);
          return;
        }

        // No restricted relationship exists.
        // Continue to the public school page.
        navigate(`/${slug}/application`, {
          replace: true,
          state: {
            requestedRole,
          },
        });
      } catch {
        if (mounted) {
          setError(
            'You are signed in, but we could not verify your membership at this school. Please try again.'
          );
        }
      } finally {
        if (mounted) {
          setMembershipChecking(false);
        }
      }
    };

    resolveExistingMembership();

    return () => {
      mounted = false;
    };
  }, [
    schoolMode,
    invitationMode,
    schoolLoading,
    school,
    isAuthenticated,
    loading,
    applicationFailed,
    restrictedAccess,
    navigate,
    slug,
    requestedRole,
    selectSchool,
  ]);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value,
    }));

    if (error) {
      setError('');
    }
  };

  const handleChooseRole = (membership) => {
    openSchoolWorkspace(membership);
  };

  const submitApplication = async () => {
    if (!school || !requestedRole) {
      return;
    }

    if (!school.accepting_applications) {
      setError(
        'This school is no longer accepting applications.'
      );
      return;
    }

    try {
      await applicationService.apply(school.id, {
        requested_role: requestedRole,
      });

      navigate('/my-applications', {
        replace: true,
        state: {
          message: `Your application to ${school.name} has been submitted successfully.`,
        },
      });
    } catch (applicationError) {
      const responseData = applicationError.response?.data;

      const message =
        responseData?.detail ||
        responseData?.non_field_errors?.[0] ||
        'Your sign-in was successful, but your application could not be submitted. You can retry from this page.';

      setError(message);
      setApplicationFailed(true);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    setError('');
    setApplicationFailed(false);
    setAvailableMemberships([]);
    setRestrictedAccess(null);

    const email = formData.email.trim().toLowerCase();
    const password = formData.password;

    if (!email || !password) {
      setError('Please enter your email address and password.');
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setError('Please enter a valid email address.');
      return;
    }

    try {
      setLoading(true);

      if (!isAuthenticated) {
        await login({
          email,
          password,
        });
      }

      // Pending invitations always take priority.
      const pendingInvitation = invitationStorage.getToken();

      if (pendingInvitation) {
        navigate('/accept-invitation', {
          replace: true,
        });
        return;
      }

      // Invitation mode must never submit a public application.
      if (invitationMode) {
        setError(
          'No pending invitation was found. Please reopen the invitation link from your email.'
        );
        return;
      }

      if (schoolMode) {
        setLogoutRedirect(`/${slug}`);
        if (!school) {
          setError(
            'The school information is unavailable. Please try again.'
          );
          return;
        }

        // Check whether the user already belongs to this school.
        const memberships = await findSchoolMemberships();

        if (memberships.length === 1) {
          openSchoolWorkspace(memberships[0]);
          return;
        }

        if (memberships.length > 1) {
          setAvailableMemberships(memberships);
          return;
        }

        // No accessible membership was found.
        // Check for employment or membership restrictions.
        const restriction = await getSchoolAccessRestriction();

        if (restriction) {
          setRestrictedAccess(restriction);
          return;
        }

        // No restriction exists. Continue with the public flow.
        if (!requestedRole) {
          navigate(`/${slug}/application`, {
            replace: true,
          });
          return;
        }

        await submitApplication();
        return;
      }

      // Ordinary BaloraEdu login.
      const destination =
        location.state?.from?.pathname || '/schools';

      navigate(destination, {
        replace: true,
      });
    } catch (err) {
      const responseData = err.response?.data;

      const message =
        responseData?.detail ||
        responseData?.non_field_errors?.[0] ||
        responseData?.email?.[0] ||
        responseData?.password?.[0] ||
        'Unable to sign in. Please check your details and try again.';

      setError(message);
    } finally {
      setLoading(false);
    }
  };

  const handleRetryApplication = async () => {
    if (!school || !requestedRole || !isAuthenticated) {
      return;
    }

    try {
      setLoading(true);
      setError('');

      // Check membership again before retrying.
      const memberships = await findSchoolMemberships();

      if (memberships.length === 1) {
        openSchoolWorkspace(memberships[0]);
        return;
      }

      if (memberships.length > 1) {
        setAvailableMemberships(memberships);
        return;
      }

      // Check restrictions before allowing another application attempt.
      const restriction = await getSchoolAccessRestriction();

      if (restriction) {
        setRestrictedAccess(restriction);
        return;
      }

      await submitApplication();
    } catch (retryError) {
      const responseData = retryError.response?.data;

      setError(
        responseData?.detail ||
          responseData?.non_field_errors?.[0] ||
          'We could not complete your request. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  if ((schoolMode || invitationMode) && schoolLoading) {
    return (
      <div className="app-loading">
        <LoaderCircle size={24} />
        <p>
          {invitationMode
            ? 'Loading invitation...'
            : 'Loading school sign-in...'}
        </p>
      </div>
    );
  }

  if ((schoolMode || invitationMode) && schoolError && !school) {
    return (
      <AuthLayout
        title={
          invitationMode
            ? 'Invitation unavailable'
            : 'School sign-in unavailable'
        }
        subtitle={schoolError}
      >
        <Link to="/" className="login-submit-button">
          Return to BaloraEdu
        </Link>
      </AuthLayout>
    );
  }

  if (membershipChecking) {
    return (
      <div className="app-loading">
        <LoaderCircle size={24} />
        <p>Checking your school membership...</p>
      </div>
    );
  }

  // Dedicated screen for users with restricted school access.
  if (restrictedAccess) {
    const schoolName =
      restrictedAccess.school?.name ||
      school?.name ||
      'this school';

    const restrictionMessages = {
      suspended: {
        title: 'School access suspended',
        message: `Your employment record at ${schoolName} is currently marked as suspended. Your access to this school's workspace has been disabled.`,
      },
      on_leave: {
        title: 'Access unavailable while on leave',
        message: `Your employment record at ${schoolName} indicates that you are currently on leave. Workspace access will remain unavailable until your employment status is updated by the school.`,
      },
      terminated: {
        title: 'Employment has ended',
        message: `Your employment record at ${schoolName} is marked as terminated. You no longer have access to this school's workspace.`,
      },
      membership_suspended: {
        title: 'School membership suspended',
        message: `Your membership at ${schoolName} has been suspended. You currently cannot access this school's workspace.`,
      },
      membership_revoked: {
        title: 'School membership revoked',
        message: `Your membership at ${schoolName} has been revoked. You no longer have access to this school's workspace.`,
      },
    };

    const restriction =
      restrictionMessages[restrictedAccess.reason] || {
        title: 'School access unavailable',
        message: `Your access to ${schoolName} is currently unavailable. Please contact the school administrator for clarification.`,
      };

    return (
      <AuthLayout
        title={restriction.title}
        subtitle="Your school workspace is currently unavailable."
      >
        <div className="login-restricted">
          <div className="login-restricted-icon">
            <LockKeyhole size={27} />
          </div>

          <h3>{restriction.title}</h3>

          <p>{restriction.message}</p>

          <div className="login-restricted-notice">
            Please contact your school's administrator if you believe
            this restriction is incorrect or need further clarification.
          </div>

          <Link to="/schools" className="login-submit-button">
            Return to BaloraEdu
            <ArrowRight size={18} />
          </Link>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title={
        invitationMode
          ? `Accept your invitation to ${school?.name || 'your school'}`
          : schoolMode
            ? `Sign in to ${school?.name || 'your school'}`
            : 'Welcome back'
      }
      subtitle={
        invitationMode
          ? 'Sign in with the email address that received this invitation to continue.'
          : schoolMode
            ? 'Use your BaloraEdu account to access your school or continue with an application.'
            : 'Sign in to access your BaloraEdu account and school workspace.'
      }
    >
      <form className="login-form" onSubmit={handleSubmit} noValidate>
        {successMessage && (
          <div className="login-success" role="status">
            <CheckCircle2 size={18} />
            <span>{successMessage}</span>
          </div>
        )}

        {schoolMode && schoolError && (
          <div className="login-error" role="alert">
            <span className="login-error-indicator" />
            {schoolError}
          </div>
        )}

        {error && (
          <div className="login-error" role="alert">
            <span className="login-error-indicator" />
            {error}
          </div>
        )}

        {availableMemberships.length > 0 ? (
          <div className="login-role-selection">
            <h3>Select your school role</h3>

            <p>
              You have more than one active role at this school.
              Choose the role you want to use.
            </p>

            {availableMemberships.map((membership) => (
              <button
                key={membership.id}
                type="button"
                className="login-submit-button"
                onClick={() => handleChooseRole(membership)}
                disabled={loading}
              >
                <span>
                  {membership.role
                    .replace(/_/g, ' ')
                    .replace(/\b\w/g, (letter) =>
                      letter.toUpperCase()
                    )}
                </span>

                <ArrowRight size={18} />
              </button>
            ))}
          </div>
        ) : (
          <>
            {applicationFailed ? (
              <button
                type="button"
                className="login-submit-button"
                onClick={handleRetryApplication}
                disabled={loading}
              >
                {loading ? (
                  <>
                    <LoaderCircle
                      size={19}
                      className="login-spinner"
                    />
                    Retrying...
                  </>
                ) : (
                  <>
                    Retry application
                    <ArrowRight size={18} />
                  </>
                )}
              </button>
            ) : (
              <>
                <div className="login-field">
                  <label htmlFor="login-email">
                    Email address
                  </label>

                  <input
                    id="login-email"
                    type="email"
                    name="email"
                    placeholder="you@example.com"
                    value={formData.email}
                    onChange={handleChange}
                    autoComplete="email"
                    required
                    disabled={loading || isAuthenticated}
                  />
                </div>

                <div className="login-field">
                  <div className="login-label-row">
                    <label htmlFor="login-password">
                      Password
                    </label>

                    <Link
                      to="/forgot-password"
                      className="login-forgot-link"
                    >
                      Forgot password?
                    </Link>
                  </div>

                  <div className="login-password-wrapper">
                    <input
                      id="login-password"
                      type={showPassword ? 'text' : 'password'}
                      name="password"
                      placeholder="Enter your password"
                      value={formData.password}
                      onChange={handleChange}
                      autoComplete="current-password"
                      required
                      disabled={loading || isAuthenticated}
                    />

                    <button
                      type="button"
                      className="login-password-toggle"
                      onClick={() =>
                        setShowPassword((previous) => !previous)
                      }
                      aria-label={
                        showPassword ? 'Hide password' : 'Show password'
                      }
                      disabled={loading}
                    >
                      {showPassword ? (
                        <EyeOff size={18} />
                      ) : (
                        <Eye size={18} />
                      )}
                    </button>
                  </div>
                </div>

                <button
                  type="submit"
                  className="login-submit-button"
                  disabled={
                    loading ||
                    (schoolMode && Boolean(schoolError))
                  }
                >
                  {loading ? (
                    <>
                      <LoaderCircle
                        size={19}
                        className="login-spinner"
                      />
                      {invitationMode
                        ? 'Signing in...'
                        : schoolMode
                          ? 'Checking school membership...'
                          : 'Signing you in...'}
                    </>
                  ) : (
                    <>
                      {invitationMode
                        ? 'Sign in to accept invitation'
                        : schoolMode
                          ? isAuthenticated
                            ? 'Continue'
                            : 'Sign in and continue'
                          : 'Sign in to your account'}

                      <ArrowRight size={18} />
                    </>
                  )}
                </button>
              </>
            )}
          </>
        )}

        <div className="login-security-note">
          <LockKeyhole size={15} />
          <span>
            Your account is protected with secure authentication.
          </span>
        </div>

        {!isAuthenticated && (
          <div className="login-register-prompt">
            Don't have an account?
            <Link
              to={
                invitationMode
                  ? `/${slug}/invitation/register`
                  : schoolMode
                    ? `/${slug}/register`
                    : '/register'
              }
              state={{
                requestedRole,
              }}
            >
              Create an account
            </Link>
          </div>
        )}

        {isAuthenticated && applicationFailed && (
          <div className="login-register-prompt">
            <Link to={`/${slug}/application`}>
              Return to school profile
            </Link>
          </div>
        )}
      </form>
    </AuthLayout>
  );
}

export default LoginPage;
