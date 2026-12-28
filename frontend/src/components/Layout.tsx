import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { api } from "../services/api";

const links = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/assets", label: "Assets" },
  { to: "/transfers", label: "Transfers" },
  { to: "/consumables", label: "Consumables" },
  { to: "/notifications", label: "Notifications" },
  { to: "/maintenance", label: "Maintenance" },
  { to: "/reports", label: "Reports" },
  { to: "/activity", label: "Activity" },
  { to: "/scan", label: "Scan" },
  { to: "/assets/import", label: "Bulk import" },
  { to: "/profile", label: "My profile" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const visibleLinks = links.filter((link) => link.to !== "/assets/import" || user?.role === "ADMIN" || user?.role === "STAFF");

  useEffect(() => {
    let active = true;
    const refreshUnread = () => {
      api
        .realtimeSnapshot()
        .then((snap) => active && setUnread(snap.unread_notifications))
        .catch(() => undefined);
    };
    refreshUnread();
    const timer = window.setInterval(refreshUnread, 60000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  const roleColor =
    user?.role === "ADMIN"
      ? "bg-blue-50 text-blue-700 border-blue-200"
      : user?.role === "STAFF"
        ? "bg-emerald-50 text-emerald-700 border-emerald-200"
        : "bg-slate-100 text-slate-600 border-slate-200";

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-6">
            <button
              type="button"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 md:hidden"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Toggle navigation menu"
            >
              <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                {mobileOpen ? (
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                ) : (
                  <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
                )}
              </svg>
            </button>

            <NavLink to="/" className="flex items-center gap-2.5 text-lg font-bold tracking-tight text-slate-900">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-indigo-600 text-xs font-extrabold text-white shadow-sm">
                AT
              </span>
              <span>
                Asset <span className="text-blue-600">Tracker</span>
              </span>
            </NavLink>

            <nav className="hidden items-center gap-1 md:flex">
              {visibleLinks.map((link) => (
                <NavLink
                  key={link.to}
                  to={link.to}
                  end={link.end}
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
                      isActive
                        ? "bg-blue-50 text-blue-700"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`
                  }
                >
                  {link.label}
                  {link.to === "/notifications" && unread > 0 && (
                    <span className="inline-flex h-5 min-w-[1.25rem] items-center justify-center rounded-full bg-red-500 px-1.5 text-[11px] font-bold text-white">
                      {unread > 99 ? "99+" : unread}
                    </span>
                  )}
                </NavLink>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden items-center gap-2.5 sm:flex">
              <div className="text-right">
                <p className="text-sm font-semibold leading-tight text-slate-800">{user?.username}</p>
                <p className="text-[11px] text-slate-500">{user?.employee_id ?? "RSP"}</p>
              </div>
              <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${roleColor}`}>
                {user?.role ?? "USER"}
              </span>
            </div>
            <button type="button" onClick={handleLogout} className="btn-secondary btn-sm">
              Sign out
            </button>
          </div>
        </div>

        {mobileOpen && (
          <nav className="border-t border-slate-200 bg-white px-4 py-3 md:hidden">
            <div className="flex flex-col gap-1">
              {visibleLinks.map((link) => (
                <NavLink
                  key={link.to}
                  to={link.to}
                  end={link.end}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                      isActive ? "bg-blue-50 text-blue-700" : "text-slate-700 hover:bg-slate-100"
                    }`
                  }
                >
                  <span>{link.label}</span>
                  {link.to === "/notifications" && unread > 0 && (
                    <span className="rounded-full bg-red-500 px-2 py-0.5 text-[11px] font-bold text-white">
                      {unread > 99 ? "99+" : unread}
                    </span>
                  )}
                </NavLink>
              ))}
            </div>
            <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-500 sm:hidden">
              <span>{user?.username} · {user?.employee_id ?? "—"}</span>
              <span className={`rounded-full border px-2 py-0.5 font-semibold ${roleColor}`}>
                {user?.role ?? "USER"}
              </span>
            </div>
          </nav>
        )}
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <Outlet />
      </main>
    </div>
  );
}
