
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAppSelector } from '@/store/hooks';

interface PublicRouteProps {
  restrictedWhenAuth?: boolean;
}

const PublicRoute = ({ restrictedWhenAuth = false }: PublicRouteProps) => {
  const { isAuthenticated } = useAppSelector((state) => state.auth);
  const location = useLocation();

  // If authenticated and route is restricted, redirect to dashboard
  if (isAuthenticated && restrictedWhenAuth) {
    // Get the intended destination or default to dashboard
    const from = (location.state as { from?: { pathname: string } })?.from?.pathname || '/dashboard';
    return <Navigate to={from} replace />;
  }

  // Render children if not authenticated or if route is not restricted
  return <Outlet />;
};

export default PublicRoute;
