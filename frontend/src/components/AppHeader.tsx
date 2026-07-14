import { Link, NavLink } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

const linkClass = ({ isActive }: { isActive: boolean }) =>
  isActive ? "text-teal-700 font-medium" : "text-slate-600 hover:text-slate-900";

// Top bar for authenticated pages: wordmark + Upload/History nav + Log out.
export function AppHeader() {
  const { logout } = useAuth();
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="max-w-5xl mx-auto flex items-center justify-between px-6 py-4">
        <Link
          to="/dashboard"
          className="font-mono font-semibold tracking-tight text-slate-700 hover:text-slate-900"
        >
          IAm-Unemployed
        </Link>
        <nav className="flex items-center gap-6 text-sm">
          <NavLink to="/dashboard" className={linkClass}>
            Upload
          </NavLink>
          <NavLink to="/history" className={linkClass}>
            History
          </NavLink>
          <NavLink to="/settings" className={linkClass}>
            Settings
          </NavLink>
          <button onClick={logout} className="text-slate-500 hover:text-slate-800">
            Log out
          </button>
        </nav>
      </div>
    </header>
  );
}
