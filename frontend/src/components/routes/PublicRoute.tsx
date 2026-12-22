import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAppSelector } from "@/store/hooks";

interface PublicRouteProps {
  restrictedWhenAuth?: boolean;
}

const PublicRoute = ({ restrictedWhenAuth = false }: PublicRouteProps) => {
  const { isAuthenticated } = useAppSelector((state) => state.auth);
  const location = useLocation();

  // If authenticated and route is restricted, redirect to dashboard
  if (isAuthenticated && restrictedWhenAuth) {
    const from = location.state?.from;
    const path = from?.pathname;
    if (
      typeof path === "string" &&
      path.startsWith("/") &&
      !path.startsWith("//") &&
      !path.includes("\\") &&
      path !== "/auth"
    ) {
      return (
        <Navigate
          to={{ pathname: path, search: from.search, hash: from.hash }}
          replace
        />
      );
    }
    return <Navigate to="/" replace />;
  }

  // Render children if not authenticated or if route is not restricted
  return <Outlet />;
};

export default PublicRoute;
