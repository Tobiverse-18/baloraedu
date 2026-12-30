
import api from './api';

const staffService = {
  // Staff profiles
  async getStaff(schoolId, params = {}) {
    const response = await api.get(
      `/schools/${schoolId}/staff/profiles/`,
      { params }
    );
    return response.data;
  },

  async getFormerStaff(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/staff/profiles/former/`
    );
    return response.data;
  },

  async removeStaff(schoolId, staffId) {
    const response = await api.post(
      `/schools/${schoolId}/staff/profiles/${staffId}/remove/`
    );
    return response.data;
  },

  async restoreStaff(schoolId, staffId) {
    const response = await api.post(
      `/schools/${schoolId}/staff/profiles/${staffId}/restore/`
    );
    return response.data;
  },

  async getStaffMember(schoolId, staffId) {
    const response = await api.get(
      `/schools/${schoolId}/staff/profiles/${staffId}/`
    );
    return response.data;
  },

  async addStaffRole(schoolId, staffId, role) {
    const response = await api.post(
      `/schools/${schoolId}/staff/profiles/${staffId}/roles/`,
      { action: 'add', role }
    );
    return response.data;
  },

  async changeStaffRole(schoolId, staffId, currentRole, role) {
    const response = await api.post(
      `/schools/${schoolId}/staff/profiles/${staffId}/roles/`,
      {
        action: 'change',
        current_role: currentRole,
        role,
      }
    );
    return response.data;
  },

    async removeStaffRole(schoolId, staffId, currentRole) {
      const response = await api.post(
        `/schools/${schoolId}/staff/profiles/${staffId}/roles/`,
        {
          action: 'remove',
          current_role: currentRole,
        }
      );
      return response.data;
    },

  async updateStaff(schoolId, staffId, data) {
    const response = await api.patch(
      `/schools/${schoolId}/staff/profiles/${staffId}/`,
      data
    );
    return response.data;
  },

  // Departments
  async getDepartments(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/staff/departments/`
    );
    return response.data;
  },

  async createDepartment(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/staff/departments/`,
      data
    );
    return response.data;
  },

  async updateDepartment(schoolId, departmentId, data) {
    const response = await api.patch(
      `/schools/${schoolId}/staff/departments/${departmentId}/`,
      data
    );
    return response.data;
  },

  // Class teacher assignments
  async getClassTeacherAssignments(schoolId, params = {}) {
    const response = await api.get(
      `/schools/${schoolId}/staff/class-teacher-assignments/`,
      { params }
    );
    return response.data;
  },

  async createClassTeacherAssignment(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/staff/class-teacher-assignments/`,
      data
    );
    return response.data;
  },

  async updateClassTeacherAssignment(schoolId, assignmentId, data) {
    const response = await api.patch(
      `/schools/${schoolId}/staff/class-teacher-assignments/${assignmentId}/`,
      data
    );
    return response.data;
  },

  // Subject-teacher assignments
  async getSubjectTeacherAssignments(schoolId, params = {}) {
    const response = await api.get(
      `/schools/${schoolId}/staff/subject-teacher-assignments/`,
      { params }
    );
    return response.data;
  },
};

export default staffService;
