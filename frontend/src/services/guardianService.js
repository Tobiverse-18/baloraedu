import api from './api';

const guardianService = {
  async list(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/guardians/`
    );
    return response.data;
  },

  async create(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/guardians/`,
      data
    );
    return response.data;
  },

  async retrieve(schoolId, guardianId) {
    const response = await api.get(
      `/schools/${schoolId}/guardians/${guardianId}/`
    );
    return response.data;
  },

  async update(schoolId, guardianId, data) {
    const response = await api.patch(
      `/schools/${schoolId}/guardians/${guardianId}/`,
      data
    );
    return response.data;
  },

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

  async listRelationships(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/guardians/relationships/`
    );
    return response.data;
  },

  async createRelationship(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/guardians/relationships/`,
      data
    );
    return response.data;
  },

  async updateRelationship(schoolId, relationshipId, data) {
    const response = await api.patch(
      `/schools/${schoolId}/guardians/relationships/${relationshipId}/`,
      data
    );
    return response.data;
  },

  async deleteRelationship(schoolId, relationshipId) {
    const response = await api.delete(
      `/schools/${schoolId}/guardians/relationships/${relationshipId}/`
    );
    return response.data;
  },
};

export default guardianService;