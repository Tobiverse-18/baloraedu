import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';

function PublicRoute() {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="app-loading">
        <p>Loading BaloraEdu...</p>
      </div>
    );
  }

  if (isAuthenticated) {
    const destination = location.state?.from || '/schools';

    return <Navigate to={destination} replace />;
  }

  return <Outlet />;
}

export default PublicRoute;