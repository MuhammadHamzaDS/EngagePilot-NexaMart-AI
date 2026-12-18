import { Navigate, Outlet, useLocation } from "react-router-dom";

import { LoadingScreen } from "../components/ui/LoadingScreen";
import { useAuth } from "./useAuth";

export function ProtectedRoute() {
  const { isAuthenticated, isInitializing } = useAuth();
  const location = useLocation();

  if (isInitializing) {
    return <LoadingScreen label="Restoring your secure session..." />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return <Outlet />;
}
