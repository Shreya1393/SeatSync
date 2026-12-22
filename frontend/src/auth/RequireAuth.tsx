import { Navigate, Outlet, useLocation } from "react-router-dom";
import { Skeleton } from "../components/ui/skeleton";
import { useAuth } from "./AuthContext";

export default function RequireAuth() {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "loading") {
    return (
      <div aria-busy="true" aria-label="Checking your session" className="space-y-4">
        <Skeleton className="h-9 w-56" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }
  if (status === "anonymous") return <Navigate to="/login" replace state={{ from: location }} />;
  return <Outlet />;
}
