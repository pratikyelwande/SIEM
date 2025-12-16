import { useEffect } from "react";
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { useAppDispatch } from "@/store/hooks";
import { loginSuccess, logout } from "@/store/slices/authSlice";
import { apiFetch } from "@/lib/api";

import Index from "./pages/Index";
import NotFound from "./pages/NotFound";
import AppLayout from "./components/layouts/AppLayout";
import PortScanner from "./pages/PortScanner";
import ScanScheduler from "./pages/ScanScheduler";
import LogAnalyzer from "./pages/LogAnalyzer";
import NetworkConfiguration from "./pages/NetworkConfiguration";
import Auth from "./pages/Auth";
import Landing from "./pages/Landing";
import PrivateRoute from "./components/routes/PrivateRoute";
import PublicRoute from "./components/routes/PublicRoute";

const queryClient = new QueryClient();

const App = () => {
    const dispatch = useAppDispatch();

    // 🔐 Sync auth state with backend on app load
    useEffect(() => {
        const token = localStorage.getItem("token");
        if (!token) return;

        apiFetch("/api/me")
            .then((user) => {
                dispatch(loginSuccess(user));
            })
            .catch(() => {
                localStorage.removeItem("token");
                dispatch(logout());
            });
    }, [dispatch]);

    return (
        <QueryClientProvider client={queryClient}>
            <TooltipProvider>
                <Toaster />
                <Sonner />
                <BrowserRouter>
                    <Routes>
                        {/* Public Routes */}
                        <Route element={<PublicRoute />}>
                            <Route path="/" element={<Landing />} />
                        </Route>

                        <Route element={<PublicRoute restrictedWhenAuth={true} />}>
                            <Route path="/auth" element={<Auth />} />
                        </Route>

                        {/* Protected Routes */}
                        <Route element={<PrivateRoute />}>
                            <Route
                                path="/dashboard"
                                element={
                                    <AppLayout>
                                        <Index />
                                    </AppLayout>
                                }
                            />
                            <Route
                                path="/portscanner"
                                element={
                                    <AppLayout>
                                        <PortScanner />
                                    </AppLayout>
                                }
                            />
                            <Route
                                path="/scheduler"
                                element={
                                    <AppLayout>
                                        <ScanScheduler />
                                    </AppLayout>
                                }
                            />
                            <Route
                                path="/logs"
                                element={
                                    <AppLayout>
                                        <LogAnalyzer />
                                    </AppLayout>
                                }
                            />
                            <Route
                                path="/network"
                                element={
                                    <AppLayout>
                                        <NetworkConfiguration />
                                    </AppLayout>
                                }
                            />
                        </Route>

                        {/* Catch All */}
                        <Route path="*" element={<NotFound />} />
                    </Routes>
                </BrowserRouter>
            </TooltipProvider>
        </QueryClientProvider>
    );
};

export default App;
