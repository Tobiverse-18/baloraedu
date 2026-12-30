
import api from './api';

const timetableService = {
  // Lesson periods
  async getPeriods(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/timetables/periods/`
    );
    return response.data;
  },

  async createPeriod(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/timetables/periods/`,
      data
    );
    return response.data;
  },

  async updatePeriod(schoolId, periodId, data) {
    const response = await api.patch(
      `/schools/${schoolId}/timetables/periods/${periodId}/`,
      data
    );
    return response.data;
  },

  // Classrooms
  async getClassrooms(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/timetables/classrooms/`
    );
    return response.data;
  },

  async createClassroom(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/timetables/classrooms/`,
      data
    );
    return response.data;
  },

  async updateClassroom(schoolId, classroomId, data) {
    const response = await api.patch(
      `/schools/${schoolId}/timetables/classrooms/${classroomId}/`,
      data
    );
    return response.data;
  },

  // Timetable management
  async getTimetables(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/timetables/`
    );
    return response.data;
  },

  async getStudentTimetable(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/timetables/student/`
    );

    return response.data;
  },

  async getTimetable(schoolId, timetableId) {
    const response = await api.get(
      `/schools/${schoolId}/timetables/${timetableId}/`
    );
    return response.data;
  },

  async createTimetable(schoolId, data) {
    const response = await api.post(
      `/schools/${schoolId}/timetables/`,
      data
    );
    return response.data;
  },

  // Timetable entries
  async createEntry(schoolId, timetableId, data) {
    const response = await api.post(
      `/schools/${schoolId}/timetables/${timetableId}/entries/`,
      data
    );
    return response.data;
  },

  async updateEntry(schoolId, timetableId, entryId, data) {
    const response = await api.patch(
      `/schools/${schoolId}/timetables/${timetableId}/entries/${entryId}/`,
      data
    );
    return response.data;
  },

  async deleteEntry(schoolId, timetableId, entryId) {
    const response = await api.delete(
      `/schools/${schoolId}/timetables/${timetableId}/entries/${entryId}/`
    );
    return response.data;
  },

  // Publishing
  async publishTimetable(schoolId, timetableId) {
    const response = await api.post(
      `/schools/${schoolId}/timetables/${timetableId}/publish/`
    );
    return response.data;
  },

  async returnToDraft(schoolId, timetableId) {
    const response = await api.post(
      `/schools/${schoolId}/timetables/${timetableId}/return-to-draft/`
    );
    return response.data;
  },
};

export default timetableService;
