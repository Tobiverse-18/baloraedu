
export function getSchoolWorkspacePath(schoolId, role) {
  const basePath = `/schools/${schoolId}`;

  switch (role) {
    case 'parent':
      return `${basePath}/parent`;

    case 'student':
      return `${basePath}/student`;

    case 'school_owner':
    case 'school_admin':
    case 'principal':
    case 'accountant':
    case 'teacher':
    case 'staff':
      return basePath;

    default:
      return '/schools';
  }
}
