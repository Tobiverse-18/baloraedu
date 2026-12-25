
import api from './api';

const academicService = {
  // Academic sessions
  getSessions: (schoolId) =>
    api.get(`/schools/${schoolId}/academics/sessions/`),

  createSession: (schoolId, data) =>
    api.post(`/schools/${schoolId}/academics/sessions/`, data),

  updateSession: (schoolId, sessionId, data) =>
    api.patch(
      `/schools/${schoolId}/academics/sessions/${sessionId}/`,
      data
    ),

  // Academic terms
  getTerms: (schoolId) =>
    api.get(`/schools/${schoolId}/academics/terms/`),

  createTerm: (schoolId, data) =>
    api.post(`/schools/${schoolId}/academics/terms/`, data),

  updateTerm: (schoolId, termId, data) =>
    api.patch(
      `/schools/${schoolId}/academics/terms/${termId}/`,
      data
    ),

  // Class levels
  getClassLevels: (schoolId) =>
    api.get(`/schools/${schoolId}/academics/class-levels/`),

  createClassLevel: (schoolId, data) =>
    api.post(`/schools/${schoolId}/academics/class-levels/`, data),

  updateClassLevel: (schoolId, classLevelId, data) =>
    api.patch(
      `/schools/${schoolId}/academics/class-levels/${classLevelId}/`,
      data
    ),

  // Classes
  getClasses: (schoolId) =>
    api.get(`/schools/${schoolId}/academics/classes/`),

  createClass: (schoolId, data) =>
    api.post(`/schools/${schoolId}/academics/classes/`, data),

  updateClass: (schoolId, classId, data) =>
    api.patch(
      `/schools/${schoolId}/academics/classes/${classId}/`,
      data
    ),
};

export default academicService;
