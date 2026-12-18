import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";

import { LoadingScreen } from "../components/ui/LoadingScreen";
import { useAuth } from "./useAuth";

interface GuestRouteProps {
  children: ReactNode;
}

export function GuestRoute({ children }: GuestRouteProps) {
  const { isAuthenticated, isInitializing } = useAuth();

  if (isInitializing) {
    return <LoadingScreen label="Preparing EngagePilot AI..." />;
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}
