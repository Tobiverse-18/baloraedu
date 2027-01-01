
import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  LoaderCircle,
  Save,
  UserRound,
} from 'lucide-react';

import guardianService from '../../services/guardianService';
import './ParentProfilePage.css';

const initialProfile = {
  first_name: '',
  last_name: '',
  email: '',
  phone_number: '',
  alternative_phone_number: '',
  occupation: '',
  address: '',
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

function ParentProfilePage({ schoolId }) {
  const [profile, setProfile] = useState(initialProfile);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadProfile = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const data = await guardianService.getParentSelfProfile(schoolId);

      setProfile({
        ...initialProfile,
        ...data,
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
      last_name: profile.last_name.trim(),
      phone_number: profile.phone_number.trim(),
      alternative_phone_number: profile.alternative_phone_number.trim(),
      occupation: profile.occupation.trim(),
      address: profile.address.trim(),
    };

    try {
      const updatedProfile = await guardianService.updateParentSelfProfile(
        schoolId,
        profileData
      );

      setProfile({
        ...initialProfile,
        ...updatedProfile,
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
      <div className="parent-profile-loading">
        <LoaderCircle size={28} className="parent-profile-spinner" />
        <p>Loading your profile...</p>
      </div>
    );
  }

  return (
    <div className="parent-profile-page">
      <div className="parent-profile-heading">
        <div>
          <span className="parent-profile-eyebrow">ACCOUNT SETTINGS</span>
          <h1>My Profile</h1>
          <p>View and update your personal information.</p>
        </div>

        <div className="parent-profile-heading-icon">
          <UserRound size={27} />
        </div>
      </div>

      {error && (
        <div className="parent-profile-alert error" role="alert">
          <AlertCircle size={19} />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="parent-profile-alert success" role="status">
          <CheckCircle2 size={19} />
          <span>{success}</span>
        </div>
      )}

      <form className="parent-profile-form" onSubmit={handleSubmit}>
        <section className="parent-profile-card">
          <div className="parent-profile-section-heading">
            <div>
              <h2>Personal Information</h2>
              <p>Keep your personal details accurate and up to date.</p>
            </div>
          </div>

          <div className="parent-profile-fields">
            <div className="parent-profile-field">
              <label htmlFor="parent-first-name">First Name</label>
              <input
                id="parent-first-name"
                type="text"
                name="first_name"
                value={profile.first_name}
                onChange={handleChange}
                placeholder="Enter your first name"
                required
              />
            </div>

            <div className="parent-profile-field">
              <label htmlFor="parent-last-name">Last Name</label>
              <input
                id="parent-last-name"
                type="text"
                name="last_name"
                value={profile.last_name}
                onChange={handleChange}
                placeholder="Enter your last name"
                required
              />
            </div>

            <div className="parent-profile-field full-width">
              <label htmlFor="parent-email">Email Address</label>
              <input
                id="parent-email"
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

            <div className="parent-profile-field">
              <label htmlFor="parent-phone">Phone Number</label>
              <input
                id="parent-phone"
                type="tel"
                name="phone_number"
                value={profile.phone_number || ''}
                onChange={handleChange}
                placeholder="Enter your phone number"
                required
              />
            </div>

            <div className="parent-profile-field">
              <label htmlFor="parent-alternative-phone">
                Alternative Phone Number
              </label>
              <input
                id="parent-alternative-phone"
                type="tel"
                name="alternative_phone_number"
                value={profile.alternative_phone_number || ''}
                onChange={handleChange}
                placeholder="Enter an alternative phone number"
              />
            </div>

            <div className="parent-profile-field full-width">
              <label htmlFor="parent-occupation">Occupation</label>
              <input
                id="parent-occupation"
                type="text"
                name="occupation"
                value={profile.occupation || ''}
                onChange={handleChange}
                placeholder="Enter your occupation"
              />
            </div>

            <div className="parent-profile-field full-width">
              <label htmlFor="parent-address">Residential Address</label>
              <textarea
                id="parent-address"
                name="address"
                value={profile.address || ''}
                onChange={handleChange}
                placeholder="Enter your residential address"
                rows={4}
              />
            </div>
          </div>
        </section>

        <div className="parent-profile-actions">
          <button
            type="submit"
            className="parent-profile-save"
            disabled={saving}
          >
            {saving ? (
              <>
                <LoaderCircle
                  size={18}
                  className="parent-profile-spinner"
                />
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

export default ParentProfilePage;
