
import React from "react";
import { NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";
import { 
  ActivitySquare, 
  Shield, 
  Network, 
  FileSearch, 
  Bell, 
  Settings, 
  BarChart3,
  HelpCircle,
  ServerCog
} from "lucide-react";
import UserNetworkInfo from "../UserNetworkInfo";

type NavItemProps = {
  to: string;
  icon: React.ElementType;
  label: string;
  end?: boolean;
};

const NavItem = ({ to, icon: Icon, label, end = false }: NavItemProps) => {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        cn(
          "flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-all hover:bg-accent",
          isActive
            ? "bg-accent text-accent-foreground font-medium"
            : "text-muted-foreground"
        )
      }
    >
      <Icon className="h-4 w-4" />
      <span>{label}</span>
    </NavLink>
  );
};

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen flex flex-col bg-[#0a0d14] text-security-light">
      {/* Header */}
      <header className="bg-[#0a0d14] border-b border-white/10 py-3 px-4 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <NavLink to="/" className="flex items-center gap-2 hover:opacity-80 transition-opacity">
            <Shield className="h-6 w-6 text-security-blue" />
            <h1 className="text-xl font-bold">SEIM</h1>
          </NavLink>
        </div>
        
        <div className="flex items-center gap-4">
          <UserNetworkInfo />
          <div className="flex items-center gap-3">
            <NavLink to="/alerts" className="p-1 relative hover:text-security-blue transition-colors">
              <Bell className="h-5 w-5" />
              <span className="absolute top-0 right-0 h-2 w-2 bg-security-red rounded-full"></span>
            </NavLink>
            <NavLink to="/settings" className="p-1 hover:text-security-blue transition-colors">
              <Settings className="h-5 w-5" />
            </NavLink>
            <NavLink to="/help" className="p-1 hover:text-security-blue transition-colors">
              <HelpCircle className="h-5 w-5" />
            </NavLink>
          </div>
        </div>
      </header>

      <div className="flex flex-1">
        {/* Sidebar */}
        <aside className="w-64 border-r border-white/10 bg-[#0f1219] p-4">
          <nav className="space-y-1">
            <NavItem to="/dashboard" icon={BarChart3} label="Dashboard" end />
            <NavItem to="/portscanner" icon={Network} label="Port Scanner" />
            <NavItem to="/logs" icon={FileSearch} label="Log Analyzer" />
            <NavItem to="/monitor" icon={ActivitySquare} label="Network Monitor" />
            <NavItem to="/servers" icon={ServerCog} label="Server Management" />
          </nav>
        </aside>

        {/* Main content */}
        <main className="flex-1 overflow-auto p-6 bg-[#0a0d14]">
          {children}
        </main>
      </div>
    </div>
  );
}
