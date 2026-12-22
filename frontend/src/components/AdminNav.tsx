import { NavLink } from "react-router-dom";
import { cn } from "../lib/utils";

const tab = ({ isActive }: { isActive: boolean }) =>
  cn(
    "-mb-px border-b-2 px-1 pb-2 text-sm font-medium transition-colors",
    isActive ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground",
  );

export default function AdminNav() {
  return (
    <nav className="mb-6 flex gap-6 border-b" aria-label="Admin sections">
      <NavLink to="/admin" end className={tab}>Dashboard</NavLink>
      <NavLink to="/admin/bookings" className={tab}>All bookings</NavLink>
    </nav>
  );
}
