import api from './api';

const applicationService = {
  async apply(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/applications/`,
      data
    );

    return response.data;
  },

  async getMyApplications() {
    const response = await api.get('/schools/applications/');
    return response.data;
  },

  async getSchoolApplications(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/applications/manage/`
    );

    return response.data;
  },

  async reviewApplication(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/applications/manage/`,
      data
    );

    return response.data;
  },
};

export default applicationService;