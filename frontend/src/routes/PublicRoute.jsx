
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import invitationStorage from '../services/invitationStorage';

function PublicRoute() {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  const hasPendingInvitation = Boolean(invitationStorage.getToken());

  if (loading) {
    return (
      <div className="app-loading">
        <p>Loading BaloraEdu...</p>
      </div>
    );
  }

  // Allow invited users to finish registration or login
  // even after their BaloraEdu account becomes authenticated.
  if (
    isAuthenticated &&
    hasPendingInvitation &&
    ['/login', '/register'].includes(location.pathname)
  ) {
    return <Outlet />;
  }

  if (isAuthenticated) {
    const destination = location.state?.from || '/schools';

    return <Navigate to={destination} replace />;
  }

  return <Outlet />;
}

export default PublicRoute;
