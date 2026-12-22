import { useEffect, useState } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { useAppDispatch } from "@/store/hooks";
import { loginSuccess, logout } from "@/store/slices/authSlice";
import { api, ApiError } from "@/lib/api";
import Auth from "./pages/Auth";
import Models from "./pages/Models";
import Lab from "./pages/Lab";
import HostHealth from "./pages/HostHealth";
import Agents from "./pages/Agents";
import Analyst from "./pages/Analyst";
import Review from "./pages/Review";
import Events from "./pages/Events";
import Network from "./pages/Network";
import Advisories from "./pages/Advisories";
import PrivateRoute from "./components/routes/PrivateRoute";
import PublicRoute from "./components/routes/PublicRoute";
import AppLayout from "./components/layouts/AppLayout";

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
            <Route path="/agents/:id/lab" element={<Lab />} />
            <Route path="/agents/:id/health" element={<HostHealth />} />
            <Route path="/agents" element={<Agents />} />
            <Route path="/events" element={<Events />} />
            <Route path="/network" element={<Network />} />
            <Route path="/advisories" element={<Advisories />} />
            <Route path="/analyst/:id?" element={<Analyst />} />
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
        <Route path="*" element={<Navigate to="/agents" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
