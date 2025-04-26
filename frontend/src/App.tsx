
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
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

const App = () => (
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
            <Route path="/dashboard" element={<AppLayout><Index /></AppLayout>} />
            <Route path="/portscanner" element={<AppLayout><PortScanner /></AppLayout>} />
            <Route path="/scheduler" element={<AppLayout><ScanScheduler /></AppLayout>} />
            <Route path="/logs" element={<AppLayout><LogAnalyzer /></AppLayout>} />
            <Route path="/network" element={<AppLayout><NetworkConfiguration /></AppLayout>} />
          </Route>

          {/* Catch All Route */}
          <Route path="*" element={<NotFound />} />
        </Routes>
      </BrowserRouter>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
