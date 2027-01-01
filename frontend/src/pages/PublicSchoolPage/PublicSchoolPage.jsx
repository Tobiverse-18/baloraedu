
import { useEffect, useState } from 'react';
import {
  Link,
  useNavigate,
  useParams,
  useLocation,
} from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  Building2,
  CheckCircle2,
  ExternalLink,
  Globe,
  GraduationCap,
  LoaderCircle,
  Mail,
  MapPin,
  Phone,
  Plus,
  School,
  ShieldCheck,
  Trash2,
  Users,
} from 'lucide-react';

import { useAuth } from '../../hooks/useAuth';
import schoolService, {
  redirectToCanonicalSchoolSlug,
} from '../../services/schoolService';
import applicationService from '../../services/applicationService';

import './PublicSchoolPage.css';

const APPLICATION_ROLES = [
  {
    value: 'student',
    label: 'Student',
    description: 'Apply to join the school as a student.',
  },
  {
    value: 'parent',
    label: 'Parent',
    description: 'Apply to connect with your child’s school.',
  },
  {
    value: 'teacher',
    label: 'Teacher',
    description: 'Apply to join the school as a teacher.',
  },
  {
    value: 'staff',
    label: 'Staff',
    description: 'Apply to join the school as a staff member.',
  },
  {
    value: 'headmaster',
    label: 'Headmaster',
    description: 'Apply to join the school as headmaster.',
  },
  {
    value: 'headmistress',
    label: 'Headmistress',
    description: 'Apply to join the school as headmistress.',
  },
  {
    value: 'head_of_school',
    label: 'Head of School',
    description: 'Apply to join the school as head of school.',
  },
  {
    value: 'principal',
    label: 'Principal',
    description: 'Apply for a principal membership.',
  },
  {
    value: 'vice_principal',
    label: 'Vice Principal',
    description: 'Apply to join the school as vice principal.',
  },
  {
    value: 'it_administrator',
    label: 'IT Administrator',
    description: 'Apply to join the school as IT administrator.',
  },
  {
    value: 'accountant',
    label: 'Accountant',
    description: 'Apply to join the school as an accountant.',
  },
];

function getErrorMessage(error) {
  const data = error.response?.data;

  if (typeof data === 'string') {
    return data;
  }

  if (typeof data?.detail === 'string') {
    return data.detail;
  }

  if (typeof data?.student_admission_numbers?.detail === 'string') {
    return data.student_admission_numbers.detail;
  }

  if (Array.isArray(data?.student_admission_numbers)) {
    return data.student_admission_numbers.join(' ');
  }

  if (typeof data?.requested_role === 'string') {
    return data.requested_role;
  }

  if (Array.isArray(data?.requested_role)) {
    return data.requested_role.join(' ');
  }

  if (Array.isArray(data?.non_field_errors)) {
    return data.non_field_errors.join(' ');
  }

  if (typeof data === 'object' && data !== null) {
    for (const value of Object.values(data)) {
      if (typeof value === 'string') return value;

      if (Array.isArray(value)) {
        return value.join(' ');
      }

      if (typeof value?.detail === 'string') {
        return value.detail;
      }
    }
  }

  return 'We could not submit your application. Please check your information and try again.';
}

function PublicSchoolPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const location = useLocation();

  const { isAuthenticated, loading: authLoading } = useAuth();

  const [school, setSchool] = useState(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [pageError, setPageError] = useState('');

  const [selectedRole, setSelectedRole] = useState(
    location.state?.requestedRole || ''
  );

  const [studentAdmissionNumbers, setStudentAdmissionNumbers] = useState(['']);

  const [submitting, setSubmitting] = useState(false);
  const [applicationSuccess, setApplicationSuccess] = useState(false);
  const [applicationError, setApplicationError] = useState('');

    useEffect(() => {
      let isMounted = true;

      const loadSchool = async () => {
        try {
          setPageLoading(true);
          setPageError('');

          const data = await schoolService.getPublicSchool(slug);

          if (isMounted) {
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
        } catch (error) {
          if (isMounted) {
            if (error.response?.status === 404) {
              setPageError(
                'We could not find this school. It may no longer be available.'
              );
            } else {
              setPageError(
                'Unable to load this school right now. Please try again.'
              );
            }
          }
        } finally {
          if (isMounted) {
            setPageLoading(false);
          }
        }
      };

      if (slug) {
        loadSchool();
      }

      return () => {
        isMounted = false;
      };
    }, [
      slug,
      location.pathname,
      location.search,
      location.hash,
      navigate,
    ]);


  const handleLogin = () => {
    navigate(`/${slug}`, {
      state: {
        requestedRole: selectedRole,
      },
    });
  };

  const handleRegister = () => {
    navigate(`/${slug}/register`, {
      state: {
        requestedRole: selectedRole,
      },
    });
  };

  const addAdmissionNumberField = () => {
    if (studentAdmissionNumbers.length >= 50) return;

    setStudentAdmissionNumbers((previous) => [
      ...previous,
      '',
    ]);
  };

  const removeAdmissionNumberField = (index) => {
    setStudentAdmissionNumbers((previous) =>
      previous.filter((_, fieldIndex) => fieldIndex !== index)
    );
  };

  const updateAdmissionNumber = (index, value) => {
    setStudentAdmissionNumbers((previous) =>
      previous.map((number, fieldIndex) =>
        fieldIndex === index ? value : number
      )
    );
  };

  const handleApplication = async (event) => {
    event.preventDefault();

    setApplicationError('');
    setApplicationSuccess(false);

    if (!selectedRole) {
      setApplicationError('Please select the role you want to apply for.');
      return;
    }

    if (!isAuthenticated) {
      handleLogin();
      return;
    }

    const admissionNumbers = studentAdmissionNumbers
      .map((number) => number.trim())
      .filter(Boolean);

    if (selectedRole === 'parent') {
      if (admissionNumbers.length === 0) {
        setApplicationError(
          'Enter at least one student admission number.'
        );
        return;
      }

      const uniqueNumbers = new Set(
        admissionNumbers.map((number) => number.toLowerCase())
      );

      if (uniqueNumbers.size !== admissionNumbers.length) {
        setApplicationError(
          'You have entered the same student admission number more than once.'
        );
        return;
      }
    }

    try {
      setSubmitting(true);

      const applicationData = {
        requested_role: selectedRole,
      };

      if (selectedRole === 'parent') {
        applicationData.student_admission_numbers = admissionNumbers;
      }

      await applicationService.apply(school.id, applicationData);

      setApplicationSuccess(true);
      setSelectedRole('');
      setStudentAdmissionNumbers(['']);
    } catch (error) {
      setApplicationError(getErrorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  if (authLoading || pageLoading) {
    return (
      <main className="public-school-state">
        <div className="public-school-loading">
          <LoaderCircle className="public-school-spinner" size={32} />
          <p>Loading school information...</p>
        </div>
      </main>
    );
  }

  if (pageError || !school) {
    return (
      <main className="public-school-state">
        <div className="public-school-state-card">
          <div className="public-school-state-icon">
            <School size={30} />
          </div>

          <h1>School unavailable</h1>

          <p>
            {pageError || 'This school could not be found.'}
          </p>

          <Link to="/" className="public-school-primary-link">
            <ArrowLeft size={17} />
            Back to BaloraEdu
          </Link>
        </div>
      </main>
    );
  }

  const applicationsOpen =
    school.status === 'active' && school.accepting_applications;

  return (
    <main className="public-school-page">
      <header className="public-school-header">
        <Link to="/" className="public-school-brand">
          <GraduationCap size={25} />
          <span>BaloraEdu</span>
        </Link>

        <div className="public-school-header-actions">
          {isAuthenticated ? (
            <Link to="/schools" className="public-school-header-link">
              My schools
            </Link>
          ) : (
            <>
              <button
                type="button"
                className="public-school-login-link"
                onClick={handleLogin}
              >
                Sign in
              </button>

              <button
                type="button"
                className="public-school-register-button"
                onClick={handleRegister}
              >
                Create account
              </button>
            </>
          )}
        </div>
      </header>

      <section className="public-school-hero">
        <div className="public-school-hero-content">
          <Link to="/" className="public-school-back-link">
            <ArrowLeft size={16} />
            Back to BaloraEdu
          </Link>

          <div className="public-school-identity">
            <div className="public-school-logo">
              {school.logo ? (
                <img
                  src={school.logo}
                  alt={`${school.name} logo`}
                />
              ) : (
                <Building2 size={42} />
              )}
            </div>

            <div className="public-school-heading">
              <span className="public-school-eyebrow">
                SCHOOL PROFILE
              </span>

              <h1>{school.name}</h1>

              <p>
                Discover the school and explore opportunities
                to become part of its community.
              </p>

              <span
                className={`public-school-status ${
                  applicationsOpen
                    ? 'public-school-status-open'
                    : 'public-school-status-closed'
                }`}
              >
                <span className="public-school-status-dot" />

                {applicationsOpen
                  ? 'Accepting applications'
                  : 'Applications currently unavailable'}
              </span>
            </div>
          </div>
        </div>
      </section>

      <section className="public-school-content">
        <div className="public-school-main">
          <div className="public-school-section-heading">
            <span>ABOUT THE SCHOOL</span>
            <h2>School information</h2>
            <p>
              Find the school's contact information and learn
              how to become part of its community.
            </p>
          </div>

          <div className="public-school-information-grid">
            <article className="public-school-info-card">
              <div className="public-school-info-icon">
                <Building2 size={21} />
              </div>

              <div>
                <span>School name</span>
                <strong>{school.name}</strong>
              </div>
            </article>

            {school.address && (
              <article className="public-school-info-card">
                <div className="public-school-info-icon">
                  <MapPin size={21} />
                </div>

                <div>
                  <span>Address</span>
                  <strong>{school.address}</strong>
                </div>
              </article>
            )}

            {school.email && (
              <article className="public-school-info-card">
                <div className="public-school-info-icon">
                  <Mail size={21} />
                </div>

                <div>
                  <span>Email address</span>
                  <a href={`mailto:${school.email}`}>
                    {school.email}
                  </a>
                </div>
              </article>
            )}

            {school.phone_number && (
              <article className="public-school-info-card">
                <div className="public-school-info-icon">
                  <Phone size={21} />
                </div>

                <div>
                  <span>Phone number</span>
                  <a href={`tel:${school.phone_number}`}>
                    {school.phone_number}
                  </a>
                </div>
              </article>
            )}

            {school.website && (
              <article className="public-school-info-card">
                <div className="public-school-info-icon">
                  <Globe size={21} />
                </div>

                <div>
                  <span>Website</span>
                  <a
                    href={
                      /^https?:\/\//i.test(school.website)
                        ? school.website
                        : `https://${school.website}`
                    }
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Visit school website
                    <ExternalLink size={14} />
                  </a>
                </div>
              </article>
            )}
          </div>

          <div className="public-school-community-card">
            <div className="public-school-community-icon">
              <Users size={25} />
            </div>

            <div>
              <h3>Become part of the school community</h3>
              <p>
                Submit an application for the role that matches
                your relationship with this school. The school
                will review your application before granting access.
              </p>
            </div>
          </div>
        </div>

        <aside className="public-school-application-card">
          <div className="public-school-application-icon">
            <GraduationCap size={27} />
          </div>

          <span className="public-school-card-eyebrow">
            JOIN THIS SCHOOL
          </span>

          <h2>Apply to join {school.name}</h2>

          <p>
            Choose the role you want to apply for and submit
            your application to the school.
          </p>

          {!applicationsOpen ? (
            <div className="public-school-closed-notice">
              <ShieldCheck size={20} />

              <span>
                This school is not currently accepting applications.
                Please check again later.
              </span>
            </div>
          ) : (
            <form
              className="public-school-application-form"
              onSubmit={handleApplication}
            >
              <label htmlFor="public-school-role">
                I want to join as
              </label>

              <select
                id="public-school-role"
                value={selectedRole}
                onChange={(event) => {
                  setSelectedRole(event.target.value);
                  setApplicationError('');
                  setApplicationSuccess(false);
                }}
                disabled={submitting}
                required
              >
                <option value="">Select a role</option>

                {APPLICATION_ROLES.map((role) => (
                  <option key={role.value} value={role.value}>
                    {role.label}
                  </option>
                ))}
              </select>

              {selectedRole && (
                <p className="public-school-role-description">
                  {
                    APPLICATION_ROLES.find(
                      (role) => role.value === selectedRole
                    )?.description
                  }
                </p>
              )}

              {selectedRole === 'parent' && (
                <div className="public-school-parent-admission-section">
                  <div className="public-school-parent-admission-heading">
                    <div>
                      <h3>Connect your children</h3>
                      <p>
                        Enter the admission number of each child currently
                        enrolled in this school.
                      </p>
                    </div>
                  </div>

                  <div className="public-school-admission-fields">
                    {studentAdmissionNumbers.map((admissionNumber, index) => (
                      <div
                        className="public-school-admission-field"
                        key={index}
                      >
                        <div className="public-school-admission-input-wrapper">
                          <label htmlFor={`student-admission-${index}`}>
                            Child {index + 1} admission number
                          </label>

                          <input
                            id={`student-admission-${index}`}
                            type="text"
                            value={admissionNumber}
                            onChange={(event) =>
                              updateAdmissionNumber(index, event.target.value)
                            }
                            placeholder="e.g. STU-10001"
                            maxLength={50}
                            disabled={submitting}
                          />
                        </div>

                        {studentAdmissionNumbers.length > 1 && (
                          <button
                            type="button"
                            className="public-school-remove-admission"
                            onClick={() => removeAdmissionNumberField(index)}
                            disabled={submitting}
                            aria-label={`Remove child ${index + 1}`}
                            title="Remove child"
                          >
                            <Trash2 size={17} />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>

                  <button
                    type="button"
                    className="public-school-add-admission"
                    onClick={addAdmissionNumberField}
                    disabled={
                      submitting || studentAdmissionNumbers.length >= 50
                    }
                  >
                    <Plus size={17} />
                    Add another child
                  </button>

                  <p className="public-school-admission-note">
                    The school will verify your application before granting
                    you access to your children's records.
                  </p>
                </div>
              )}

              {applicationError && (
                <div className="public-school-application-error" role="alert">
                  {applicationError}
                </div>
              )}

              {applicationSuccess && (
                <div className="public-school-application-success" role="status">
                  <CheckCircle2 size={19} />

                  <span>
                    Your application has been submitted successfully.
                    You can track its progress in My Applications.
                  </span>
                </div>
              )}

              <button
                type="submit"
                className="public-school-apply-button"
                disabled={submitting}
              >
                {submitting ? (
                  <>
                    <LoaderCircle
                      size={18}
                      className="public-school-spinner"
                    />
                    Submitting...
                  </>
                ) : (
                  <>
                    Submit application
                    <ArrowRight size={18} />
                  </>
                )}
              </button>

              {isAuthenticated ? (
                <Link
                  to="/my-applications"
                  className="public-school-applications-link"
                >
                  View my applications
                </Link>
              ) : (
                <p className="public-school-account-note">
                  You need a BaloraEdu account to apply.
                  <button
                    type="button"
                    onClick={handleRegister}
                  >
                    Create an account
                  </button>
                  {' '}or{' '}
                  <button
                    type="button"
                    onClick={handleLogin}
                  >
                    sign in
                  </button>.
                </p>
              )}
            </form>
          )}
        </aside>
      </section>

      <footer className="public-school-footer">
        <span>© {new Date().getFullYear()} BaloraEdu</span>
        <span>Designed &amp; Developed by Balora</span>
      </footer>
    </main>
  );
}

export default PublicSchoolPage;
