
import {
  createContext,
  useCallback,
  useMemo,
  useState,
} from 'react';

import schoolSelectionStorage from '../services/schoolSelectionStorage';

const SchoolContext = createContext(null);

export function SchoolProvider({ children }) {
  const [selectedSchoolId, setSelectedSchoolId] = useState(
    () => schoolSelectionStorage.getSchoolId()
  );

  const [selectedRole, setSelectedRole] = useState(
    () => schoolSelectionStorage.getRole()
  );

  const selectSchool = useCallback((schoolId, role) => {
    if (!schoolId || !role) {
      throw new Error('A valid school ID and role are required.');
    }

    schoolSelectionStorage.setSelection(schoolId, role);

    setSelectedSchoolId(String(schoolId));
    setSelectedRole(role);
  }, []);

  const clearSelection = useCallback(() => {
    schoolSelectionStorage.clearSelection();

    setSelectedSchoolId(null);
    setSelectedRole(null);
  }, []);

  const value = useMemo(
    () => ({
      selectedSchoolId,
      selectedRole,
      hasSelectedSchool: Boolean(
        selectedSchoolId && selectedRole
      ),
      selectSchool,
      clearSelection,
    }),
    [
      selectedSchoolId,
      selectedRole,
      selectSchool,
      clearSelection,
    ]
  );

  return (
    <SchoolContext.Provider value={value}>
      {children}
    </SchoolContext.Provider>
  );
}

export default SchoolContext;
