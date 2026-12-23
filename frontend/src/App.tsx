import { lazy, useEffect, useState } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { useAppDispatch } from "@/store/hooks";
import { loginSuccess, logout } from "@/store/slices/authSlice";
import { api, ApiError } from "@/lib/api";
import Auth from "./pages/Auth";
import PrivateRoute from "./components/routes/PrivateRoute";
import PublicRoute from "./components/routes/PublicRoute";
import AppLayout from "./components/layouts/AppLayout";

const Overview = lazy(() => import("./pages/Overview"));
const Settings = lazy(() => import("./pages/Settings"));
const Models = lazy(() => import("./pages/Models"));
const Lab = lazy(() => import("./pages/Lab"));
const HostNetwork = lazy(() => import("./pages/HostNetwork"));
const Assessment = lazy(() => import("./pages/Assessment"));
const UnifiedFindings = lazy(() => import("./pages/UnifiedFindings"));
const HostHealth = lazy(() => import("./pages/HostHealth"));
const Agents = lazy(() => import("./pages/Agents"));
const NetworkAnalyst = lazy(() => import("./pages/NetworkAnalyst"));
const Analyst = lazy(() => import("./pages/Analyst"));
const Review = lazy(() => import("./pages/Review"));
const Events = lazy(() => import("./pages/Events"));
const Network = lazy(() => import("./pages/Network"));
const Advisories = lazy(() => import("./pages/Advisories"));

export default function App() {
  const dispatch = useAppDispatch();
  const [status, setStatus] = useState("loading");
  useEffect(() => {
    const expire = () => dispatch(logout());
    window.addEventListener("session-expired", expire);
    api
      .me()
      .then((user) => {
        dispatch(loginSuccess(user));
        setStatus("ready");
      })
      .catch((error) =>
        setStatus(
          error instanceof ApiError && error.status === 401
            ? "ready"
            : "failed",
        ),
      );
    return () => window.removeEventListener("session-expired", expire);
  }, [dispatch]);
  if (status !== "ready")
    return (
      <main className="p-12" role="status">
        {status === "loading" ? (
          "Checking session…"
        ) : (
          <>
            Session service unavailable.{" "}
            <button className="underline" onClick={() => location.reload()}>
              Retry
            </button>
          </>
        )}
      </main>
    );
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<PublicRoute restrictedWhenAuth />}>
          <Route path="/auth" element={<Auth />} />
        </Route>
        <Route element={<PrivateRoute />}>
          <Route element={<AppLayout />}>
            <Route index element={<Overview />} />
            <Route path="/dashboard" element={<Navigate to="/" replace />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/agents/:id/lab" element={<Lab />} />
            <Route path="/agents/:id/health" element={<HostHealth />} />
            <Route path="/host" element={<HostNetwork />} />
            <Route path="/assessment" element={<Assessment />} />
            <Route path="/agents" element={<Agents />} />
            <Route path="/events" element={<Events />} />
            <Route path="/network" element={<Network />} />
            <Route path="/advisories" element={<Advisories />} />
            <Route
              path="/analyst/network/:workspace/:kind/:id"
              element={<NetworkAnalyst />}
            />
            <Route path="/analyst/:id?" element={<Analyst />} />
            <Route path="/findings" element={<UnifiedFindings />} />
            <Route path="/alerts/:id?" element={<Review screen="alerts" />} />
            <Route
              path="/incidents/:id?"
              element={<Review screen="incidents" />}
            />
            <Route path="/models" element={<Models />} />
            <Route path="/scoring" element={<Review screen="scoring" />} />
            <Route path="/logs" element={<Navigate to="/events" replace />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
