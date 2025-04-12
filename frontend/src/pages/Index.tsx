
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/use-toast";
import { Network, FileText, Bell, BarChart3, Shield, Laptop, Wifi, RefreshCw, Clock } from "lucide-react";

const Index = () => {
  const { toast } = useToast();
  const [activeTab, setActiveTab] = useState("overview");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight mb-2">Welcome to SEIM</h1>
        <p className="text-muted-foreground">
          A lightweight SIEM system for network monitoring and threat detection
        </p>
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <Card className="hover:shadow-md transition-all hover:border-security-blue cursor-pointer animate-fade-in">
          <Link to="/portscanner" className="block h-full">
            <CardHeader className="pb-2">
              <div className="bg-blue-50 w-12 h-12 rounded-lg flex items-center justify-center mb-2">
                <Network className="h-6 w-6 text-security-blue" />
              </div>
              <CardTitle>Port Scanner</CardTitle>
              <CardDescription>
                Scan your network for open ports and services
              </CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">
                Discover potential vulnerabilities through comprehensive port scanning
              </p>
            </CardContent>
            <CardFooter>
              <Button size="sm" variant="outline" className="w-full">
                Launch Scanner
              </Button>
            </CardFooter>
          </Link>
        </Card>

        <Card className="hover:shadow-md transition-all hover:border-yellow-600 cursor-pointer animate-fade-in" style={{ animationDelay: '0.1s' }}>
          <Link to="/logs" className="block h-full">
            <CardHeader className="pb-2">
              <div className="bg-yellow-50 w-12 h-12 rounded-lg flex items-center justify-center mb-2">
                <FileText className="h-6 w-6 text-yellow-600" />
              </div>
              <CardTitle>Log Analyzer</CardTitle>
              <CardDescription>
                Collect and analyze system logs
              </CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">
                Aggregate and search through logs to identify security events
              </p>
            </CardContent>
            <CardFooter>
              <Button size="sm" variant="outline" className="w-full">
                View Logs
              </Button>
            </CardFooter>
          </Link>
        </Card>

        <Card className="hover:shadow-md transition-all hover:border-purple-600 cursor-pointer animate-fade-in" style={{ animationDelay: '0.2s' }}>
          <Link to="/network" className="block h-full">
            <CardHeader className="pb-2">
              <div className="bg-purple-50 w-12 h-12 rounded-lg flex items-center justify-center mb-2">
                <Wifi className="h-6 w-6 text-purple-600" />
              </div>
              <CardTitle>Network Config</CardTitle>
              <CardDescription>
                Configure network settings
              </CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">
                Manage IP/MAC addresses and interface configurations
              </p>
            </CardContent>
            <CardFooter>
              <Button size="sm" variant="outline" className="w-full">
                Configure Network
              </Button>
            </CardFooter>
          </Link>
        </Card>

        <Card className="opacity-70 animate-fade-in" style={{ animationDelay: '0.3s' }}>
          <CardHeader className="pb-2">
            <div className="bg-red-50 w-12 h-12 rounded-lg flex items-center justify-center mb-2">
              <Bell className="h-6 w-6 text-red-600" />
            </div>
            <CardTitle>Alert System</CardTitle>
            <CardDescription>
              Real-time security alerts
            </CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">
              Receive notifications when suspicious activity is detected
            </p>
          </CardContent>
          <CardFooter>
            <Button size="sm" variant="outline" className="w-full" disabled>
              Coming Soon
            </Button>
          </CardFooter>
        </Card>
      </div>

      <div className="border rounded-lg p-6 bg-gradient-to-r from-blue-950/30 to-indigo-950/30 animate-fade-in border-white/5 mt-6" style={{ animationDelay: '0.4s' }}>
        <div className="flex items-start gap-4">
          <div className="bg-[#121620] p-3 rounded-full shadow-sm border border-white/5">
            <Shield className="h-6 w-6 text-security-blue" />
          </div>
          <div>
            <h3 className="text-lg font-medium mb-2">Getting Started with SEIM</h3>
            <p className="text-muted-foreground mb-4">
              Begin by exploring the Port Scanner to identify open services on your network. This will help you discover potential vulnerabilities and understand your network topology.
            </p>
            <Button asChild>
              <Link to="/portscanner">
                Launch Port Scanner
              </Link>
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Index;
