import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export default function Layout() {
  const { user, status, logout } = useAuth();
  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">SeatSync</Link>
        <nav>
          <NavLink to="/" end>Search</NavLink>
          {status === "authenticated" && user ? (
            <>
              <NavLink to="/bookings" end>My bookings</NavLink>
              {user.role === "admin" ? <NavLink to="/admin">Admin</NavLink> : null}
              <NavLink to="/account">{user.email}</NavLink>
              <button type="button" className="link" onClick={() => void logout()}>Log out</button>
            </>
          ) : (
            <>
              <NavLink to="/login">Log in</NavLink>
              <NavLink to="/signup">Sign up</NavLink>
            </>
          )}
        </nav>
      </header>
      <main className="container">
        <Outlet />
      </main>
    </>
  );
}
