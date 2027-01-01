import api from './api';

const assignmentService = {
  getAssignments: (schoolId) =>
    api.get(`/schools/${schoolId}/assignments/`),

  createAssignment: (schoolId, formData) =>
    api.post(
      `/schools/${schoolId}/assignments/`,
      formData,
      {
        headers: {
          'Content-Type': undefined,
        },
      }
    ),

  getMyAssignments: (schoolId) =>
    api.get(`/schools/${schoolId}/assignments/my/`),
};

export default assignmentService;