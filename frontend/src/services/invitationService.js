import api from './api';

const invitationService = {
  async list(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/invitations/`
    );

    return response.data;
  },

  async create(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/invitations/`,
      data
    );

    return response.data;
  },

  async revoke(schoolId, invitationId) {
    const response = await api.delete(
      `/schools/${schoolId}/invitations/${invitationId}/`
    );

    return response.data;
  },

  async accept(token) {
    const response = await api.post(
      '/schools/invitations/accept/',
      { token }
    );

    return response.data;
  },
};

export default invitationService;