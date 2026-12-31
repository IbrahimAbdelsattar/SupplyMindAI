import { useEffect } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuthContext } from '@/contexts/AuthContext';


const ROLE_HIERARCHY: Record<string, number> = {
  admin: 4,
  manager: 3,
  analyst: 2,
  viewer: 1,
};

interface ProtectedRouteProps {
  children: React.ReactNode;
  requiredRole?: 'admin' | 'manager' | 'analyst' | 'viewer';
  /** Only for the change-password page itself. */
  allowPendingPassword?: boolean;
}

export const ProtectedRoute = ({
  children,
  requiredRole,
  allowPendingPassword = false,
}: ProtectedRouteProps) => {
  const location = useLocation();
  const { user, userRole, isLoading } = useAuthContext();

  // Show nothing while checking auth state
  if (isLoading) {
    return null;
  }

  // Not authenticated — redirect to login with return URL
  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  // Temporary password: the API refuses everything else until it is replaced
  if (user.mustChangePassword && !allowPendingPassword) {
    return <Navigate to="/change-password" replace />;
  }

  // Role check — a missing or unknown role is denied
  if (requiredRole) {
    const userLevel = ROLE_HIERARCHY[userRole ?? ''] ?? 0;
    const requiredLevel = ROLE_HIERARCHY[requiredRole];
    if (userLevel < requiredLevel) {
      return <Navigate to="/unauthorized" replace />;
    }
  }

  return <>{children}</>;
};
