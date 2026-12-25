import api from './api';

const enrollmentService = {
  async getEnrollments(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/students/enrollments/`
    );
    return response.data;
  },

  async createEnrollment(schoolId, enrollmentData) {
    const response = await api.post(
      `/schools/${schoolId}/students/enrollments/`,
      enrollmentData
    );
    return response.data;
  },

  async updateEnrollment(schoolId, enrollmentId, enrollmentData) {
    const response = await api.patch(
      `/schools/${schoolId}/students/enrollments/${enrollmentId}/`,
      enrollmentData
    );
    return response.data;
  },

  async getSessions(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/academics/sessions/`
    );
    return response.data;
  },

  async getClasses(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/academics/classes/`
    );
    return response.data;
  },
};

export default enrollmentService;