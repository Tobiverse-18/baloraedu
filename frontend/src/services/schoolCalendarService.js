
import api from './api';

const schoolCalendarService = {
  async getMyPermissions(schoolId) {
    const response = await api.get(
      `/schools/${schoolId}/my-permissions/`
    );

    return response.data;
  },

  async getEvents(schoolId, filters = {}) {
    const response = await api.get(
      `/schools/${schoolId}/calendar/`,
      {
        params: {
          start_date: filters.startDate,
          end_date: filters.endDate,
          event_type: filters.eventType,
        },
      }
    );

    return response.data;
  },

  async getDayStatus(schoolId, date) {
    const response = await api.get(
      `/schools/${schoolId}/calendar/day-status/`,
      {
        params: { date },
      }
    );

    return response.data;
  },

  async createEvent(schoolId, eventData) {
    const response = await api.post(
      `/schools/${schoolId}/calendar/`,
      eventData
    );

    return response.data;
  },

  async updateEvent(schoolId, eventId, eventData) {
    const response = await api.patch(
      `/schools/${schoolId}/calendar/${eventId}/`,
      eventData
    );

    return response.data;
  },

  async deleteEvent(schoolId, eventId) {
    const response = await api.delete(
      `/schools/${schoolId}/calendar/${eventId}/`
    );

    return response.data;
  },
};

export default schoolCalendarService;
