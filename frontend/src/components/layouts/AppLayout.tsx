import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useAppDispatch, useAppSelector } from "@/store/hooks";
import { logout } from "@/store/slices/authSlice";
import { api, message } from "@/lib/api";

export default function AppLayout() {
  const user = useAppSelector((state) => state.auth.user);
  const dispatch = useAppDispatch();
  const [error, setError] = useState("");
  async function signOut() {
    try {
      await api.logout();
      dispatch(logout());
    } catch (e) {
      setError(message(e));
    }
  }
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <header className="border-b border-zinc-800">
        <nav className="max-w-6xl mx-auto px-6 py-5 flex items-center flex-wrap gap-6 text-sm">
          <span className="flex gap-2 items-center font-semibold tracking-widest">
            <ShieldCheck className="text-teal-400" /> SIEM
          </span>
          <NavLink className="aria-[current=page]:text-teal-300" to="/agents">
            Agents
          </NavLink>
          <NavLink className="aria-[current=page]:text-teal-300" to="/events">
            Events
          </NavLink>
          <NavLink className="aria-[current=page]:text-teal-300" to="/network">
            Network
          </NavLink>
          <NavLink
            className="aria-[current=page]:text-teal-300"
            to="/advisories"
          >
            Advisories
          </NavLink>
          <NavLink className="aria-[current=page]:text-teal-300" to="/alerts">
            Alerts
          </NavLink>
          <NavLink
            className="aria-[current=page]:text-teal-300"
            to="/incidents"
          >
            Incidents
          </NavLink>
          <NavLink className="aria-[current=page]:text-teal-300" to="/scoring">
            Scoring
          </NavLink>
          <NavLink className="aria-[current=page]:text-teal-300" to="/analyst">
            AI Analyst
          </NavLink>
          <NavLink className="aria-[current=page]:text-teal-300" to="/models">
            Models
          </NavLink>
          <span className="ml-auto text-zinc-400 truncate">{user?.name}</span>
          <button onClick={signOut}>Sign out</button>
        </nav>
      </header>
      <main className="max-w-6xl mx-auto px-6 py-10">
        {error && <p role="alert">{error}</p>}
        <Outlet />
      </main>
    </div>
  );
}
