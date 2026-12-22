import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "./AuthContext";

export default function RequireAdmin() {
  const { status, user } = useAuth();
  const location = useLocation();
  if (status === "loading") return <p className="muted">Loading…</p>;
  if (status === "anonymous") return <Navigate to="/login" replace state={{ from: location }} />;
  if (user?.role !== "admin") {
    return (
      <section className="narrow">
        <h1>Not authorised</h1>
        <p className="muted">You need an admin account to view this page.</p>
      </section>
    );
  }
  return <Outlet />;
}
