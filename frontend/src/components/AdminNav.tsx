import { NavLink } from "react-router-dom";

export default function AdminNav() {
  return (
    <nav className="tabs" aria-label="Admin sections">
      <NavLink to="/admin" end>Dashboard</NavLink>
      <NavLink to="/admin/bookings">All bookings</NavLink>
    </nav>
  );
}
