
import api from './api';

const schoolService = {
  async registerSchool(schoolData) {
    const response = await api.post('/schools/register/', schoolData);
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

  async getDashboard(schoolId) {
    const response = await api.get(`/schools/${schoolId}/dashboard/`);
    return response.data;
  },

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

  async updateStudent(schoolId, studentId, studentData) {
    const response = await api.patch(
      `/schools/${schoolId}/students/${studentId}/`,
      studentData
    );
    return response.data;
  },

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

export default schoolService;
