import { useEffect, useState } from 'react';
import {
  Link,
  useLocation,
  useNavigate,
  useParams,
} from 'react-router-dom';
import {
  ArrowRight,
  Eye,
  EyeOff,
  LoaderCircle,
  Mail,
  Plus,
  Trash2,
} from 'lucide-react';

import AuthLayout from '../../layouts/AuthLayout/AuthLayout';
import { useAuth } from '../../hooks/useAuth';

import authService from '../../services/authService';
import applicationService from '../../services/applicationService';
import invitationStorage from '../../services/invitationStorage';
import schoolService, {
  redirectToCanonicalSchoolSlug,
} from '../../services/schoolService';

import './RegisterPage.css';

const APPLICATION_ROLES = [
  { value: 'student', label: 'Student' },
  { value: 'parent', label: 'Parent' },
  { value: 'teacher', label: 'Teacher' },
  { value: 'staff', label: 'Staff' },
  { value: 'principal', label: 'Principal' },
  { value: 'headmaster', label: 'Headmaster' },
  { value: 'headmistress', label: 'Headmistress' },
  { value: 'head_of_school', label: 'Head of School' },
  { value: 'vice_principal', label: 'Vice Principal' },
  { value: 'it_administrator', label: 'IT Administrator' },
  { value: 'accountant', label: 'Accountant' },
];

function RegisterPage({ schoolMode = false, invitationMode = false }) {
  const navigate = useNavigate();
  const location = useLocation();
  const { slug } = useParams();

  const { login, isAuthenticated } = useAuth();

  const hasPendingInvitation = Boolean(invitationStorage.getToken());

  const [school, setSchool] = useState(null);
  const [schoolLoading, setSchoolLoading] = useState(
    schoolMode || invitationMode
  );
  const [schoolError, setSchoolError] = useState('');

  const [selectedRole, setSelectedRole] = useState(
    location.state?.requestedRole || ''
  );

  const [formData, setFormData] = useState({
    first_name: '',
    last_name: '',
    email: '',
    phone_number: '',
    password: '',
    password_confirmation: '',
  });

  const [studentAdmissionNumbers, setStudentAdmissionNumbers] = useState([
    '',
  ]);

  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);
  const [recoveryMode, setRecoveryMode] = useState('');

  const isParentApplication =
    schoolMode && selectedRole === 'parent';

  // Load school information for public registration and invitation registration.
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

          // Public applications require applications to be enabled.
          // Invitations do not depend on this setting.
          if (schoolMode && !data.accepting_applications) {
            setSchoolError(
              'This school is currently not accepting membership applications.'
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

  // Handle visitors who are already authenticated.
  useEffect(() => {
    if (
      schoolLoading ||
      loading ||
      !isAuthenticated ||
      recoveryMode
    ) {
      return;
    }

    if (invitationMode) {
      if (invitationStorage.getToken()) {
        navigate('/accept-invitation', { replace: true });
      } else {
        navigate(`/${slug}/invitation`, { replace: true });
      }

      return;
    }

    if (!schoolMode || !school) return;

    navigate(`/${slug}/application`, {
      replace: true,
      state: {
        requestedRole: selectedRole,
      },
    });
  }, [
    schoolMode,
    invitationMode,
    schoolLoading,
    loading,
    school,
    isAuthenticated,
    recoveryMode,
    navigate,
    slug,
    selectedRole,
  ]);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value,
    }));

    setErrors((previous) => ({
      ...previous,
      [name]: '',
      general: '',
    }));
  };

  const handleAdmissionNumberChange = (index, value) => {
    setStudentAdmissionNumbers((previous) =>
      previous.map((number, currentIndex) =>
        currentIndex === index ? value : number
      )
    );

    setErrors((previous) => ({
      ...previous,
      student_admission_numbers: '',
      general: '',
    }));
  };

  const addAdmissionNumberField = () => {
    setStudentAdmissionNumbers((previous) => {
      if (previous.length >= 50) return previous;

      return [...previous, ''];
    });
  };

  const removeAdmissionNumberField = (index) => {
    setStudentAdmissionNumbers((previous) =>
      previous.filter((_, currentIndex) => currentIndex !== index)
    );

    setErrors((previous) => ({
      ...previous,
      student_admission_numbers: '',
    }));
  };

  const validateForm = () => {
    const newErrors = {};

    if (!formData.first_name.trim()) {
      newErrors.first_name = 'First name is required.';
    }

    if (!formData.last_name.trim()) {
      newErrors.last_name = 'Last name is required.';
    }

    if (!formData.email.trim()) {
      newErrors.email = 'Email address is required.';
    } else if (
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email.trim())
    ) {
      newErrors.email = 'Enter a valid email address.';
    }

    if (!formData.phone_number.trim()) {
      newErrors.phone_number = 'Phone number is required.';
    }

    if (!formData.password) {
      newErrors.password = 'Password is required.';
    }

    if (!formData.password_confirmation) {
      newErrors.password_confirmation = 'Please confirm your password.';
    } else if (formData.password !== formData.password_confirmation) {
      newErrors.password_confirmation = 'Passwords do not match.';
    }

    if (!acceptedTerms) {
      newErrors.terms = 'Please accept the terms to continue.';
    }

    // Only public school applications require selecting a role.
    if (schoolMode) {
      const validRole = APPLICATION_ROLES.some(
        (role) => role.value === selectedRole
      );

      if (!validRole) {
        newErrors.requested_role = 'Please select your role at this school.';
      }

      if (!school || !school.accepting_applications) {
        newErrors.general =
          'This school is not currently accepting applications.';
      }
    }

    // Parent applications must include at least one valid admission number.
    if (isParentApplication) {
      const admissionNumbers = studentAdmissionNumbers
        .map((number) => number.trim())
        .filter(Boolean);

      if (admissionNumbers.length === 0) {
        newErrors.student_admission_numbers =
          'Enter at least one student admission number.';
      } else {
        const normalizedNumbers = admissionNumbers.map((number) =>
          number.toLowerCase()
        );

        const hasDuplicates =
          new Set(normalizedNumbers).size !== normalizedNumbers.length;

        if (hasDuplicates) {
          newErrors.student_admission_numbers =
            'You have entered the same admission number more than once.';
        }
      }
    }

    if (invitationMode && !invitationStorage.getToken()) {
      newErrors.general =
        'Your invitation link is missing or invalid. Please reopen the invitation link from your email.';
    }

    setErrors(newErrors);

    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (!validateForm()) return;

    const registrationData = {
      first_name: formData.first_name.trim(),
      last_name: formData.last_name.trim(),
      email: formData.email.trim().toLowerCase(),
      phone_number: formData.phone_number.trim(),
      password: formData.password,
      password_confirmation: formData.password_confirmation,
    };

    let accountCreated = false;
    let signedIn = false;

    try {
      setLoading(true);
      setErrors({});
      setRecoveryMode('');

      // Parent registration creates the account and application
      // together through the atomic backend endpoint.
      if (isParentApplication) {
        await schoolService.registerParent(school.id, {
          ...registrationData,
          student_admission_numbers: studentAdmissionNumbers
            .map((number) => number.trim())
            .filter(Boolean),
        });
      } else {
        await authService.register(registrationData);
      }

      accountCreated = true;

      // Public school application registration.
      if (schoolMode) {
        await login({
          email: registrationData.email,
          password: formData.password,
        });

        signedIn = true;

        // Other application roles retain their existing flow.
        // Parent applications were already submitted atomically.
        if (!isParentApplication) {
          await applicationService.apply(school.id, {
            requested_role: selectedRole,
          });
        }

        navigate('/my-applications', {
          replace: true,
          state: {
            message: `Your application to ${school.name} has been submitted successfully.`,
          },
        });

        return;
      }

      // Invitation registration: create account, sign in, accept invitation.
      if (invitationMode || invitationStorage.getToken()) {
        await login({
          email: registrationData.email,
          password: formData.password,
        });

        signedIn = true;

        navigate('/accept-invitation', { replace: true });
        return;
      }

      // Ordinary BaloraEdu registration.
      navigate('/login', {
        replace: true,
        state: {
          from: location.state?.from,
          message:
            'Your account has been created successfully. You can now sign in.',
        },
      });
    } catch (error) {
      const responseData = error.response?.data;

      if (schoolMode && accountCreated && !signedIn) {
        setRecoveryMode('login');

        setErrors({
          general:
            'Your account was created successfully, but automatic sign-in could not be completed. Please use the school sign-in page to continue.',
        });
      } else if (
        (invitationMode || hasPendingInvitation) &&
        accountCreated &&
        !signedIn
      ) {
        navigate(
          invitationMode
            ? `/${slug}/invitation/login`
            : '/login',
          {
            replace: true,
            state: {
              message:
                'Your account was created, but automatic sign-in failed. Sign in using the invited email address to accept your school invitation.',
            },
          }
        );

        return;
      } else if (schoolMode && accountCreated && signedIn) {
        setRecoveryMode('application');

        setErrors({
          general:
            'Your account was created and you are signed in, but we could not submit your school application. Return to the school profile to retry.',
        });
      } else if (responseData && typeof responseData === 'object') {
        const backendErrors = {};

        Object.entries(responseData).forEach(([field, messages]) => {
          if (
            field === 'student_admission_numbers' &&
            messages &&
            typeof messages === 'object' &&
            !Array.isArray(messages)
          ) {
            const detail = messages.detail || '';
            const invalidNumbers = Array.isArray(messages.invalid_numbers)
              ? messages.invalid_numbers
              : [];

            backendErrors[field] = [
              detail,
              invalidNumbers.length
                ? `Invalid admission numbers: ${invalidNumbers.join(', ')}`
                : '',
            ]
              .filter(Boolean)
              .join(' ');
          } else {
            backendErrors[field] = Array.isArray(messages)
              ? messages.join(' ')
              : String(messages);
          }
        });

        setErrors({
          ...backendErrors,
          general:
            backendErrors.detail ||
            backendErrors.non_field_errors ||
            '',
        });
      } else {
        setErrors({
          general: 'Unable to create your account. Please try again.',
        });
      }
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
            ? 'Loading invitation registration...'
            : 'Loading school registration...'}
        </p>
      </div>
    );
  }

  if ((schoolMode || invitationMode) && schoolError && !school) {
    return (
      <AuthLayout
        title={
          invitationMode
            ? 'Invitation registration unavailable'
            : 'School registration unavailable'
        }
        subtitle={schoolError}
      >
        <Link to="/" className="register-submit-button">
          Return to BaloraEdu
        </Link>
      </AuthLayout>
    );
  }

  const pageTitle = invitationMode
    ? `Join ${school?.name || 'your school'}`
    : schoolMode
      ? `Join ${school?.name || 'your school'}`
      : 'Create your account';

  const pageSubtitle = invitationMode
    ? 'Create your BaloraEdu account to accept your school invitation.'
    : schoolMode
      ? 'Create your BaloraEdu account and submit your membership application.'
      : hasPendingInvitation
        ? 'Create your BaloraEdu account to continue with your school invitation.'
        : 'Join BaloraEdu and get started with a smarter school management experience.';

  return (
    <AuthLayout title={pageTitle} subtitle={pageSubtitle}>
      <form className="register-form" onSubmit={handleSubmit} noValidate>
        {schoolMode && school && (
          <div className="register-invitation-notice" role="status">
            <Mail size={20} />

            <div>
              <strong>Applying to {school.name}</strong>
              <p>
                Creating an account does not automatically grant school access.
                Your application must be reviewed by the school.
              </p>
            </div>
          </div>
        )}

        {(invitationMode || (!schoolMode && hasPendingInvitation)) && (
          <div className="register-invitation-notice" role="status">
            <Mail size={20} />

            <div>
              <strong>
                You've been invited to join {school?.name || 'a school'}
              </strong>
              <p>
                Register with the exact email address that received your
                invitation. After creating your account, you'll sign in
                and accept the invitation.
              </p>
            </div>
          </div>
        )}

        {schoolMode && (
          <div className="register-field">
            <label htmlFor="register-requested-role">
              Your role at this school
            </label>

            <select
              id="register-requested-role"
              value={selectedRole}
              onChange={(event) => {
                setSelectedRole(event.target.value);
                setErrors((previous) => ({
                  ...previous,
                  requested_role: '',
                  student_admission_numbers: '',
                  general: '',
                }));
              }}
              disabled={loading}
              required
            >
              <option value="">Select your role</option>

              {APPLICATION_ROLES.map((role) => (
                <option key={role.value} value={role.value}>
                  {role.label}
                </option>
              ))}
            </select>

            {errors.requested_role && (
              <span className="register-field-error">
                {errors.requested_role}
              </span>
            )}
          </div>
        )}

        {isParentApplication && (
          <div className="register-admission-section">
            <div className="register-admission-heading">
              <div>
                <strong>Link your children to your account</strong>
                <p>
                  Enter the admission number of each child currently enrolled
                  in this school. The school will verify your request before
                  granting parent access.
                </p>
              </div>
            </div>

            <div className="register-admission-fields">
              {studentAdmissionNumbers.map((number, index) => (
                <div
                  className="register-admission-row"
                  key={index}
                >
                  <div className="register-field">
                    <label htmlFor={`student-admission-${index}`}>
                      Student admission number {index + 1}
                    </label>

                    <input
                      id={`student-admission-${index}`}
                      type="text"
                      value={number}
                      onChange={(event) =>
                        handleAdmissionNumberChange(
                          index,
                          event.target.value
                        )
                      }
                      placeholder="Enter admission number"
                      autoComplete="off"
                      disabled={loading || recoveryMode !== ''}
                    />
                  </div>

                  {studentAdmissionNumbers.length > 1 && (
                    <button
                      type="button"
                      className="register-remove-admission"
                      onClick={() => removeAdmissionNumberField(index)}
                      disabled={loading || recoveryMode !== ''}
                      aria-label={`Remove admission number ${index + 1}`}
                      title="Remove admission number"
                    >
                      <Trash2 size={17} />
                    </button>
                  )}
                </div>
              ))}
            </div>

            <button
              type="button"
              className="register-add-admission"
              onClick={addAdmissionNumberField}
              disabled={
                loading ||
                recoveryMode !== '' ||
                studentAdmissionNumbers.length >= 50
              }
            >
              <Plus size={17} />
              Add another child
            </button>

            {errors.student_admission_numbers && (
              <span className="register-field-error">
                {errors.student_admission_numbers}
              </span>
            )}
          </div>
        )}

        {errors.general && (
          <div className="register-error" role="alert">
            {errors.general}
          </div>
        )}

        {recoveryMode === 'login' && (
          <Link
            to={`/${slug}`}
            state={{ requestedRole: selectedRole }}
            className="register-submit-button"
          >
            Continue to school sign in
            <ArrowRight size={18} />
          </Link>
        )}

        {recoveryMode === 'application' && (
          <Link
            to={`/${slug}/application`}
            state={{ requestedRole: selectedRole }}
            className="register-submit-button"
          >
            Return to school profile
            <ArrowRight size={18} />
          </Link>
        )}

        <div className="register-name-grid">
          <div className="register-field">
            <label htmlFor="register-first-name">First name</label>
            <input
              id="register-first-name"
              type="text"
              name="first_name"
              placeholder="First name"
              value={formData.first_name}
              onChange={handleChange}
              autoComplete="given-name"
              disabled={loading || recoveryMode !== ''}
              required
            />
            {errors.first_name && (
              <span className="register-field-error">
                {errors.first_name}
              </span>
            )}
          </div>

          <div className="register-field">
            <label htmlFor="register-last-name">Last name</label>
            <input
              id="register-last-name"
              type="text"
              name="last_name"
              placeholder="Last name"
              value={formData.last_name}
              onChange={handleChange}
              autoComplete="family-name"
              disabled={loading || recoveryMode !== ''}
              required
            />
            {errors.last_name && (
              <span className="register-field-error">
                {errors.last_name}
              </span>
            )}
          </div>
        </div>

        <div className="register-field">
          <label htmlFor="register-email">Email address</label>
          <input
            id="register-email"
            type="email"
            name="email"
            placeholder="you@example.com"
            value={formData.email}
            onChange={handleChange}
            autoComplete="email"
            disabled={loading || recoveryMode !== ''}
            required
          />

          {(invitationMode || (!schoolMode && hasPendingInvitation)) && (
            <small>
              This must match the email address where you received
              the school invitation.
            </small>
          )}

          {errors.email && (
            <span className="register-field-error">{errors.email}</span>
          )}
        </div>

        <div className="register-field">
          <label htmlFor="register-phone">Phone number</label>
          <input
            id="register-phone"
            type="tel"
            name="phone_number"
            placeholder="e.g. 08012345678"
            value={formData.phone_number}
            onChange={handleChange}
            autoComplete="tel"
            disabled={loading || recoveryMode !== ''}
            required
          />
          {errors.phone_number && (
            <span className="register-field-error">
              {errors.phone_number}
            </span>
          )}
        </div>

        <div className="register-field">
          <label htmlFor="register-password">Password</label>

          <div className="register-password-wrapper">
            <input
              id="register-password"
              type={showPassword ? 'text' : 'password'}
              name="password"
              placeholder="Create a password"
              value={formData.password}
              onChange={handleChange}
              autoComplete="new-password"
              disabled={loading || recoveryMode !== ''}
              required
            />

            <button
              type="button"
              className="register-password-toggle"
              onClick={() => setShowPassword((previous) => !previous)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              disabled={loading || recoveryMode !== ''}
            >
              {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>

          {errors.password && (
            <span className="register-field-error">{errors.password}</span>
          )}
        </div>

        <div className="register-field">
          <label htmlFor="register-confirm-password">
            Confirm password
          </label>

          <div className="register-password-wrapper">
            <input
              id="register-confirm-password"
              type={showConfirmation ? 'text' : 'password'}
              name="password_confirmation"
              placeholder="Enter your password again"
              value={formData.password_confirmation}
              onChange={handleChange}
              autoComplete="new-password"
              disabled={loading || recoveryMode !== ''}
              required
            />

            <button
              type="button"
              className="register-password-toggle"
              onClick={() => setShowConfirmation((previous) => !previous)}
              aria-label={
                showConfirmation ? 'Hide password' : 'Show password'
              }
              disabled={loading || recoveryMode !== ''}
            >
              {showConfirmation ? (
                <EyeOff size={18} />
              ) : (
                <Eye size={18} />
              )}
            </button>
          </div>

          {errors.password_confirmation && (
            <span className="register-field-error">
              {errors.password_confirmation}
            </span>
          )}
        </div>

        <div className="register-terms">
          <label>
            <input
              type="checkbox"
              checked={acceptedTerms}
              onChange={(event) => {
                setAcceptedTerms(event.target.checked);
                setErrors((previous) => ({
                  ...previous,
                  terms: '',
                }));
              }}
              disabled={loading || recoveryMode !== ''}
            />

            <span>
              I agree to the BaloraEdu terms and conditions and privacy policy.
            </span>
          </label>

          {errors.terms && (
            <span className="register-field-error">{errors.terms}</span>
          )}
        </div>

        <button
          type="submit"
          className="register-submit-button"
          disabled={
            loading ||
            recoveryMode !== '' ||
            (schoolMode &&
              (!school?.accepting_applications || Boolean(schoolError)))
          }
        >
          {loading ? (
            <>
              <LoaderCircle size={19} className="register-spinner" />
              {schoolMode
                ? 'Creating account and applying...'
                : 'Creating your account...'}
            </>
          ) : (
            <>
              {invitationMode
                ? 'Create account and accept invitation'
                : schoolMode
                  ? 'Create account and apply'
                  : 'Create account'}
              <ArrowRight size={18} />
            </>
          )}
        </button>

        {!recoveryMode && (
          <div className="register-login-prompt">
            Already have an account?

            <Link
              to={
                invitationMode
                  ? `/${slug}/invitation/login`
                  : schoolMode
                    ? `/${slug}`
                    : '/login'
              }
              state={{
                from: location.state?.from,
                requestedRole: selectedRole,
              }}
            >
              Sign in
            </Link>
          </div>
        )}
      </form>
    </AuthLayout>
  );
}

export default RegisterPage;