import api from './api';

const attendanceService = {
  async getRoster(schoolId, filters) {
    const response = await api.get(
      `/schools/${schoolId}/attendance/roster/`,
      {
        params: {
          class_id: filters.classId,
          session_id: filters.sessionId,
          date: filters.date,
        },
      }
    );

    return response.data;
  },

  async markAttendance(schoolId, attendanceData) {
    const response = await api.post(
      `/schools/${schoolId}/attendance/mark/`,
      attendanceData
    );

    return response.data;
  },

  async getHistory(schoolId, filters) {
    const response = await api.get(
      `/schools/${schoolId}/attendance/history/`,
      {
        params: {
          class_id: filters.classId,
          session_id: filters.sessionId,
          start_date: filters.startDate,
          end_date: filters.endDate,
          ...(filters.studentId
            ? { student_id: filters.studentId }
            : {}),
          ...(filters.status
            ? { status: filters.status }
            : {}),
        },
      }
    );

    return response.data;
  },
};

export default attendanceService;