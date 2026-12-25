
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
import { useAuth } from '../../hooks/useAuth';

import applicationService from '../../services/applicationService';
import invitationStorage from '../../services/invitationStorage';
import schoolService from '../../services/schoolService';

import './LoginPage.css';

function LoginPage({ schoolMode = false }) {
  const navigate = useNavigate();
  const location = useLocation();
  const { slug } = useParams();

  const { login, isAuthenticated } = useAuth();

  const successMessage = location.state?.message || '';
  const requestedRole = location.state?.requestedRole || '';

  const [school, setSchool] = useState(null);
  const [schoolLoading, setSchoolLoading] = useState(schoolMode);
  const [schoolError, setSchoolError] = useState('');

  const [formData, setFormData] = useState({
    email: '',
    password: '',
  });

  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [applicationFailed, setApplicationFailed] = useState(false);

  useEffect(() => {
    if (!schoolMode || !slug) return;

    let mounted = true;

    const loadSchool = async () => {
      try {
        setSchoolLoading(true);
        setSchoolError('');

        const data = await schoolService.getPublicSchool(slug);

        if (mounted) {
          setSchool(data);

          if (!data.accepting_applications) {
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
  }, [schoolMode, slug]);

  // Redirect existing authenticated visitors only when no
  // sign-in/application operation is currently running.
  useEffect(() => {
    if (
      !schoolMode ||
      schoolLoading ||
      !school ||
      !isAuthenticated ||
      loading ||
      applicationFailed
    ) {
      return;
    }

    navigate(`/school/${slug}`, {
      replace: true,
      state: {
        requestedRole,
      },
    });
  }, [
    schoolMode,
    schoolLoading,
    school,
    isAuthenticated,
    loading,
    applicationFailed,
    navigate,
    slug,
    requestedRole,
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

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setApplicationFailed(false);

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

    let signedIn = isAuthenticated;

    try {
      setLoading(true);

      if (!signedIn) {
        await login({
          email,
          password,
        });

        signedIn = true;
      }

      const pendingInvitation = invitationStorage.getToken();

      if (pendingInvitation) {
        navigate('/accept-invitation', { replace: true });
        return;
      }

      if (schoolMode) {
        if (!school) {
          setError(
            'The school information is unavailable. Please try again.'
          );
          return;
        }

        if (!requestedRole) {
          navigate(`/school/${slug}`, { replace: true });
          return;
        }

        if (!school.accepting_applications) {
          setError(
            'This school is no longer accepting applications. You are signed in, but no application was submitted.'
          );
          return;
        }

        try {
          await applicationService.apply(school.id, {
            requested_role: requestedRole,
          });
        } catch (applicationError) {
          const responseData = applicationError.response?.data;

          const message =
            responseData?.detail ||
            responseData?.non_field_errors?.[0] ||
            'Your sign-in was successful, but your application could not be submitted. You can retry from this page.';

          setError(message);
          setApplicationFailed(true);
          return;
        }

        navigate('/my-applications', {
          replace: true,
          state: {
            message: `Your application to ${school.name} has been submitted successfully.`,
          },
        });

        return;
      }

      const destination = location.state?.from?.pathname || '/schools';

      navigate(destination, { replace: true });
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

      setError(
        responseData?.detail ||
          responseData?.non_field_errors?.[0] ||
          'We could not submit your application. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  if (schoolMode && schoolLoading) {
    return (
      <div className="app-loading">
        <LoaderCircle size={24} />
        <p>Loading school sign-in...</p>
      </div>
    );
  }

  if (schoolMode && schoolError && !school) {
    return (
      <AuthLayout
        title="School sign-in unavailable"
        subtitle={schoolError}
      >
        <Link to="/" className="login-submit-button">
          Return to BaloraEdu
        </Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title={schoolMode ? `Sign in to ${school?.name || 'your school'}` : 'Welcome back'}
      subtitle={
        schoolMode
          ? 'Use your BaloraEdu account to continue with this school.'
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

        {applicationFailed && (
          <button
            type="button"
            className="login-submit-button"
            onClick={handleRetryApplication}
            disabled={loading}
          >
            {loading ? (
              <>
                <LoaderCircle size={19} className="login-spinner" />
                Submitting application...
              </>
            ) : (
              <>
                Retry application
                <ArrowRight size={18} />
              </>
            )}
          </button>
        )}

        {!applicationFailed && (
          <>
            <div className="login-field">
              <label htmlFor="login-email">Email address</label>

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
                <label htmlFor="login-password">Password</label>

                <Link to="/forgot-password" className="login-forgot-link">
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
                  onClick={() => setShowPassword((previous) => !previous)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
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
              disabled={loading || (schoolMode && Boolean(schoolError))}
            >
              {loading ? (
                <>
                  <LoaderCircle size={19} className="login-spinner" />
                  {schoolMode
                    ? 'Signing in and applying...'
                    : 'Signing you in...'}
                </>
              ) : (
                <>
                  {schoolMode
                    ? isAuthenticated
                      ? 'Continue with application'
                      : 'Sign in and continue'
                    : 'Sign in to your account'}
                  <ArrowRight size={18} />
                </>
              )}
            </button>
          </>
        )}

        <div className="login-security-note">
          <LockKeyhole size={15} />
          <span>Your account is protected with secure authentication.</span>
        </div>

        {!isAuthenticated && (
          <div className="login-register-prompt">
            Don't have an account?

            <Link
              to={schoolMode ? `/school/${slug}/register` : '/register'}
              state={{
                from: location.state?.from,
                requestedRole,
              }}
            >
              Create an account
            </Link>
          </div>
        )}

        {isAuthenticated && applicationFailed && (
          <div className="login-register-prompt">
            <Link to={`/school/${slug}`}>
              Return to school profile
            </Link>
          </div>
        )}
      </form>
    </AuthLayout>
  );
}

export default LoginPage;
