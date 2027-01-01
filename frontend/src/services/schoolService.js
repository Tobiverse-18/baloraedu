
import api from './api';

const schoolService = {
  async registerSchool(schoolData) {
    const response = await api.post('/schools/register/', schoolData);
    return response.data;
  },

  async registerParent(schoolId, registrationData) {
    const response = await api.post(
      `/schools/${schoolId}/parent-registration/`,
      registrationData
    );

    return response.data;
  },

  async getMySchools() {
    const response = await api.get('/schools/my-schools/');
    return response.data;
  },

  async getMySchoolAccessStatus(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/my-access-status/`
    );
    return response.data;
  },

  async getPublicSchool(slug) {
    const response = await api.get(`/schools/public/${slug}/`);
    return response.data;
  },

  async getWorkspace(schoolId) {
    const response = await api.get(`/schools/${schoolId}/workspace/`);
    return response.data;
  },

  async getSchoolBranding(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/branding/`
    );
    return response.data;
  },

  async getDashboard(schoolId) {
    const response = await api.get(`/schools/${schoolId}/dashboard/`);
    return response.data;
  },

  // Students
  async getStudents(schoolId) {
    const response = await api.get(`/schools/${schoolId}/students/`);
    return response.data;
  },

  async getFormerStudents(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/students/former/`
    );
    return response.data;
  },

  async removeStudent(schoolId, studentId) {
    const response = await api.post(
      `/schools/${schoolId}/students/${studentId}/remove/`
    );
    return response.data;
  },

  async restoreStudent(schoolId, studentId) {
    const response = await api.post(
      `/schools/${schoolId}/students/${studentId}/restore/`
    );
    return response.data;
  },

  async createStudent(schoolId, studentData) {
    const response = await api.post(
      `/schools/${schoolId}/students/`,
      studentData
    );
    return response.data;
  },

  async getStudent(schoolId, studentId) {
    const response = await api.get(
      `/schools/${schoolId}/students/${studentId}/`
    );
    return response.data;
  },

  async getStudentDashboard(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/students/me/`
    );
    return response.data;
  },

  async getStudentSchoolBranding(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/students/branding/`
    );
    return response.data;
  },

  async updateStudent(schoolId, studentId, studentData) {
    const response = await api.patch(
      `/schools/${schoolId}/students/${studentId}/`,
      studentData
    );
    return response.data;
  },

  // Parent portal
  async getParentGuardianProfile(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/guardians/`
    );
    return response.data;
  },

  // Student self-profile
  async getStudentSelfProfile(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/students/me/profile/`
    );
    return response.data;
  },

  async updateStudentSelfProfile(schoolId, profileData) {
    const response = await api.patch(
      `/schools/${schoolId}/students/me/profile/`,
      profileData
    );
    return response.data;
  },

  // Parent self-profile
  async getParentSelfProfile(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/guardians/me/profile/`
    );
    return response.data;
  },

  async updateParentSelfProfile(schoolId, profileData) {
    const response = await api.patch(
      `/schools/${schoolId}/guardians/me/profile/`,
      profileData
    );
    return response.data;
  },

  async getParentGuardianRelationships(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/guardians/relationships/`
    );
    return response.data;
  },

  async getParentChildren(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/students/`
    );
    return response.data;
  },

  async getParentEnrollments(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/students/enrollments/`
    );
    return response.data;
  },

  // Member permissions
  async getMemberPermissions(schoolId, membershipId) {
    const response = await api.get(
      `/schools/${schoolId}/members/${membershipId}/permissions/`
    );
    return response.data;
  },

  async updateMemberPermission(
    schoolId,
    membershipId,
    permission,
    isGranted
  ) {
    const response = await api.post(
      `/schools/${schoolId}/members/${membershipId}/permissions/`,
      {
        permission,
        is_granted: isGranted,
      }
    );
    return response.data;
  },

  async removeMemberPermission(schoolId, membershipId, permission) {
    const response = await api.delete(
      `/schools/${schoolId}/members/${membershipId}/permissions/${permission}/`
    );
    return response.data;
  },
};

// Redirect old school URLs to the school's current canonical slug.
export function redirectToCanonicalSchoolSlug(
  data,
  currentSlug,
  location,
  navigate
) {
  if (!data?.slug || data.slug === currentSlug) {
    return false;
  }

  const canonicalPath = location.pathname.replace(
    /^\/[^/]+/,
    `/${data.slug}`
  );

  navigate(
    {
      pathname: canonicalPath,
      search: location.search,
      hash: location.hash,
    },
    {
      replace: true,
      state: location.state,
    }
  );

  return true;
}

export default schoolService;
