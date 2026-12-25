const SCHOOL_ID_KEY = 'balora_selected_school_id';
const SCHOOL_ROLE_KEY = 'balora_selected_school_role';

const schoolSelectionStorage = {
  getSchoolId() {
    return sessionStorage.getItem(SCHOOL_ID_KEY);
  },

  getRole() {
    return sessionStorage.getItem(SCHOOL_ROLE_KEY);
  },

  setSelection(schoolId, role) {
    if (!schoolId || !role) {
      throw new Error('A school and role are required.');
    }

    sessionStorage.setItem(SCHOOL_ID_KEY, String(schoolId));
    sessionStorage.setItem(SCHOOL_ROLE_KEY, role);
  },

  clearSelection() {
    sessionStorage.removeItem(SCHOOL_ID_KEY);
    sessionStorage.removeItem(SCHOOL_ROLE_KEY);
  },
};

export default schoolSelectionStorage;