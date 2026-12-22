import { LogOut, Menu, Ticket, User, X } from "lucide-react";
import { useEffect, useRef, useState, type MouseEvent } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { toast } from "sonner";
import { useAuth } from "../auth/AuthContext";
import { cn } from "../lib/utils";
import ErrorBoundary from "./ErrorBoundary";
import ServerWakeBanner from "./ServerWakeBanner";
import ThemeToggle from "./ThemeToggle";
import { Button, buttonVariants } from "./ui/button";

const navLink = ({ isActive }: { isActive: boolean }) =>
  cn(
    "inline-flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors hover:bg-accent hover:text-accent-foreground",
    isActive ? "bg-accent text-accent-foreground" : "text-muted-foreground",
  );

export default function Layout() {
  const { user, status, logout } = useAuth();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const mainRef = useRef<HTMLElement>(null);
  const firstRender = useRef(true);

  useEffect(() => setMenuOpen(false), [location.pathname]);

  // After client-side navigation keyboard and screen-reader users start at the new content.
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    mainRef.current?.focus();
  }, [location.pathname]);

  const signedIn = status === "authenticated" && user;

  function signOut() {
    void logout();
    toast("Logged out");
  }

  function skipToContent(e: MouseEvent) {
    e.preventDefault();
    mainRef.current?.focus();
  }

  const links = (
    <>
      <NavLink to="/" end className={navLink}>Search</NavLink>
      {signedIn ? (
        <>
          <NavLink to="/bookings" end className={navLink}>My bookings</NavLink>
          {user.role === "admin" ? <NavLink to="/admin" className={navLink}>Admin</NavLink> : null}
          <NavLink to="/account" className={navLink}>
            <User className="size-4" aria-hidden="true" />
            {user.email}
          </NavLink>
          <Button type="button" variant="ghost" size="sm" onClick={signOut}>
            <LogOut aria-hidden="true" />
            Log out
          </Button>
        </>
      ) : (
        <>
          <NavLink to="/login" className={navLink}>Log in</NavLink>
          <Link to="/signup" className={buttonVariants({ size: "sm" })}>Sign up</Link>
        </>
      )}
    </>
  );

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        onClick={skipToContent}
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:z-50 focus:rounded-md focus:bg-background focus:px-3 focus:py-2 focus:shadow-md"
      >
        Skip to main content
      </a>
      <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
          <Link to="/" className="flex items-center gap-2 text-lg font-bold tracking-tight">
            <span className="rounded-lg bg-primary p-1.5 text-primary-foreground">
              <Ticket className="size-5" aria-hidden="true" />
            </span>
            SeatSync
          </Link>
          <div className="flex items-center gap-1">
            <nav className="hidden items-center gap-1 md:flex" aria-label="Main">{links}</nav>
            <ThemeToggle />
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="md:hidden"
              aria-label={menuOpen ? "Close menu" : "Open menu"}
              aria-expanded={menuOpen}
              aria-controls="mobile-menu"
              onClick={() => setMenuOpen((open) => !open)}
            >
              {menuOpen ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
            </Button>
          </div>
        </div>
        {menuOpen ? (
          <nav id="mobile-menu" className="flex flex-col items-start gap-1 border-t px-4 py-3 md:hidden" aria-label="Mobile">
            {links}
          </nav>
        ) : null}
      </header>

      <ServerWakeBanner />

      <main id="main" ref={mainRef} tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 outline-none">
        <ErrorBoundary resetKey={location.pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>

      <footer className="border-t py-6 text-center text-sm text-muted-foreground">
        SeatSync is a portfolio project. Payments are simulated and no real money moves.
      </footer>
    </div>
  );
}
