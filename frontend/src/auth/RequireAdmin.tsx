import { ShieldAlert } from "lucide-react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { Skeleton } from "../components/ui/skeleton";
import { useAuth } from "./AuthContext";

export default function RequireAdmin() {
  const { status, user } = useAuth();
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
  if (user?.role !== "admin") {
    return (
      <section className="mx-auto flex max-w-md flex-col items-center gap-4 pt-10 text-center">
        <div className="rounded-full bg-destructive/10 p-4">
          <ShieldAlert className="size-8 text-destructive" aria-hidden="true" />
        </div>
        <h1 className="text-2xl font-bold tracking-tight">Not authorised</h1>
        <p className="text-muted-foreground">You need an admin account to view this page.</p>
      </section>
    );
  }
  return <Outlet />;
}
