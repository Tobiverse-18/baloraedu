
import { Navigate, Outlet, useParams } from 'react-router-dom';
import { useSchool } from '../hooks/useSchool';
import { getSchoolWorkspacePath } from '../utils/schoolRoleRouting';

const STAFF_ROLES = [
  'school_owner',
  'school_admin',
  'principal',
  'accountant',
  'teacher',
  'staff',
];

const VALID_ROLES = [
  ...STAFF_ROLES,
  'parent',
  'student',
];

function SchoolRoleRoute({
  studentOnly = false,
  parentOnly = false,
}) {
  const { schoolId } = useParams();

  const {
    selectedSchoolId,
    selectedRole,
    hasSelectedSchool,
  } = useSchool();

  // A valid school and role must be selected.
  if (
    !hasSelectedSchool ||
    String(selectedSchoolId) !== String(schoolId)
  ) {
    return <Navigate to="/schools" replace />;
  }

  // Reject unknown or unsupported roles.
  if (!VALID_ROLES.includes(selectedRole)) {
    return <Navigate to="/schools" replace />;
  }

  // Student portal protection.
  if (studentOnly) {
    if (selectedRole !== 'student') {
      return (
        <Navigate
          to={getSchoolWorkspacePath(schoolId, selectedRole)}
          replace
        />
      );
    }

    return <Outlet />;
  }

  // Parent portal protection.
  if (parentOnly) {
    if (selectedRole !== 'parent') {
      return (
        <Navigate
          to={getSchoolWorkspacePath(schoolId, selectedRole)}
          replace
        />
      );
    }

    return <Outlet />;
  }

  // Default: staff workspace protection.
  if (!STAFF_ROLES.includes(selectedRole)) {
    return (
      <Navigate
        to={getSchoolWorkspacePath(schoolId, selectedRole)}
        replace
      />
    );
  }

  return <Outlet />;
}

export default SchoolRoleRoute;
