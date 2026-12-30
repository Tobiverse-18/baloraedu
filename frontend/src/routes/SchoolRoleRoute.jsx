
import { Navigate, Outlet, useParams } from 'react-router-dom';

import { useSchool } from '../hooks/useSchool';

function SchoolRoleRoute({ studentOnly = false }) {
  const { schoolId } = useParams();

  const {
    selectedSchoolId,
    selectedRole,
    hasSelectedSchool,
  } = useSchool();

  // A school must be selected, and it must match the URL.
  if (
    !hasSelectedSchool ||
    String(selectedSchoolId) !== String(schoolId)
  ) {
    return <Navigate to="/schools" replace />;
  }

  const isStudent = selectedRole === 'student';

  // Students must use their dedicated dashboard.
  if (isStudent && !studentOnly) {
    return (
      <Navigate
        to={`/schools/${schoolId}/student`}
        replace
      />
    );
  }

  // Non-students cannot access the student dashboard.
  if (!isStudent && studentOnly) {
    return (
      <Navigate
        to={`/schools/${schoolId}`}
        replace
      />
    );
  }

  return <Outlet />;
}

export default SchoolRoleRoute;
