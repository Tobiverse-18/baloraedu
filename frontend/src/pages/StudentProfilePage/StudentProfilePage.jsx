
import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, LoaderCircle, Save, UserRound } from 'lucide-react';

import schoolService from '../../services/schoolService';
import './StudentProfilePage.css';

const initialProfile = {
  first_name: '',
  middle_name: '',
  last_name: '',
  date_of_birth: '',
  gender: '',
  email: '',
  phone_number: '',
};

function getErrorMessage(error) {
  const data = error?.response?.data;

  if (!data) {
    return 'Something went wrong. Please try again.';
  }

  if (typeof data === 'string') {
    return data;
  }

  if (data.detail) {
    return data.detail;
  }

  const firstError = Object.values(data).flat()[0];

  return typeof firstError === 'string'
    ? firstError
    : 'Please check your information and try again.';
}

function StudentProfilePage({ schoolId }) {
  const [profile, setProfile] = useState(initialProfile);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadProfile = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const data = await schoolService.getStudentSelfProfile(schoolId);

      setProfile({
        ...initialProfile,
        ...data,
        date_of_birth: data.date_of_birth || '',
      });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setProfile((previous) => ({
      ...previous,
      [name]: value,
    }));

    setSuccess('');
    setError('');
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    setSaving(true);
    setError('');
    setSuccess('');

    const profileData = {
      first_name: profile.first_name.trim(),
      middle_name: profile.middle_name.trim(),
      last_name: profile.last_name.trim(),
      date_of_birth: profile.date_of_birth || null,
      gender: profile.gender,
      phone_number: profile.phone_number.trim(),
    };

    try {
      const updatedProfile = await schoolService.updateStudentSelfProfile(
        schoolId,
        profileData
      );

      setProfile({
        ...initialProfile,
        ...updatedProfile,
        date_of_birth: updatedProfile.date_of_birth || '',
      });

      setSuccess('Your profile has been updated successfully.');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="student-profile-loading">
        <LoaderCircle size={28} className="student-profile-spinner" />
        <p>Loading your profile...</p>
      </div>
    );
  }

  return (
    <div className="student-profile-page">
      <div className="student-profile-heading">
        <div>
          <span className="student-profile-eyebrow">ACCOUNT SETTINGS</span>
          <h1>My Profile</h1>
          <p>View and update your personal information.</p>
        </div>

        <div className="student-profile-heading-icon">
          <UserRound size={27} />
        </div>
      </div>

      {error && (
        <div className="student-profile-alert error" role="alert">
          <AlertCircle size={19} />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="student-profile-alert success" role="status">
          <CheckCircle2 size={19} />
          <span>{success}</span>
        </div>
      )}

      <form className="student-profile-form" onSubmit={handleSubmit}>
        <section className="student-profile-card">
          <div className="student-profile-section-heading">
            <div>
              <h2>Personal Information</h2>
              <p>Keep your personal details accurate and up to date.</p>
            </div>
          </div>

          <div className="student-profile-fields">
            <div className="student-profile-field">
              <label htmlFor="student-first-name">First Name</label>
              <input
                id="student-first-name"
                type="text"
                name="first_name"
                value={profile.first_name}
                onChange={handleChange}
                placeholder="Enter your first name"
                required
              />
            </div>

            <div className="student-profile-field">
              <label htmlFor="student-middle-name">Middle Name</label>
              <input
                id="student-middle-name"
                type="text"
                name="middle_name"
                value={profile.middle_name}
                onChange={handleChange}
                placeholder="Enter your middle name"
              />
            </div>

            <div className="student-profile-field">
              <label htmlFor="student-last-name">Last Name</label>
              <input
                id="student-last-name"
                type="text"
                name="last_name"
                value={profile.last_name}
                onChange={handleChange}
                placeholder="Enter your last name"
                required
              />
            </div>

            <div className="student-profile-field">
              <label htmlFor="student-date-of-birth">Date of Birth</label>
              <input
                id="student-date-of-birth"
                type="date"
                name="date_of_birth"
                value={profile.date_of_birth}
                onChange={handleChange}
              />
            </div>

            <div className="student-profile-field">
            <label htmlFor="student-gender">Gender</label>
            <select
                id="student-gender"
                name="gender"
                value={profile.gender || ''}
                onChange={handleChange}
            >
                <option value="">Select gender</option>
                <option value="male">Male</option>
                <option value="female">Female</option>
                <option value="other">Other</option>
            </select>
            </div>

            <div className="student-profile-field">
              <label htmlFor="student-phone">Phone Number</label>
              <input
                id="student-phone"
                type="tel"
                name="phone_number"
                value={profile.phone_number || ''}
                onChange={handleChange}
                placeholder="Enter your phone number"
              />
            </div>

            <div className="student-profile-field full-width">
              <label htmlFor="student-email">Email Address</label>
              <input
                id="student-email"
                type="email"
                value={profile.email || ''}
                readOnly
                disabled
              />
              <small>
                Your email address is linked to your login account and cannot
                be changed here.
              </small>
            </div>
          </div>
        </section>

        <div className="student-profile-actions">
          <button
            type="submit"
            className="student-profile-save"
            disabled={saving}
          >
            {saving ? (
              <>
                <LoaderCircle size={18} className="student-profile-spinner" />
                Saving Changes...
              </>
            ) : (
              <>
                <Save size={18} />
                Save Changes
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}

export default StudentProfilePage;
