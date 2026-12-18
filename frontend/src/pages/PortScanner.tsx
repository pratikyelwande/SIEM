
import React, { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Shield, Fingerprint, Network, RefreshCcw, CalendarClock } from "lucide-react";
import ScanForm from "@/components/port-scanner/ScanForm";
import ScanResults from "@/components/port-scanner/ScanResults";
import { useToast } from "@/hooks/use-toast";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import ScheduleForm from "@/components/scan-scheduler/ScheduleForm";
import ScheduledScans from "@/components/scan-scheduler/ScheduledScans";

export default function PortScanner() {
  const [scanHistory, setScanHistory] = useState<Array<{
    id: number;
    target: string;
    profile: string;
    timestamp: Date;
    status: "completed" | "failed";
  }>>([]);
  
  const [currentScan, setCurrentScan] = useState<{
    target: string;
    profile: string;
    command: string;
  } | null>(null);
  
  const { toast } = useToast();
  const [activeTab, setActiveTab] = useState("scan");

  const handleStartScan = (target: string, profile: string, command: string) => {
    setCurrentScan({ target, profile, command });
    
    const newScanId = (scanHistory.length > 0 ? Math.max(...scanHistory.map(s => s.id)) : 0) + 1;
    
    setTimeout(() => {
      setScanHistory(prev => [
        {
          id: newScanId,
          target,
          profile,
          timestamp: new Date(),
          status: "completed"
        },
        ...prev
      ]);
      
      toast({
        title: "Scan completed",
        description: `Finished ${profile} scan on ${target}`,
      });
    }, 3000);
  };

  const handleClearHistory = () => {
    setScanHistory([]);
    toast({
      title: "History cleared",
      description: "Scan history has been cleared",
    });
  };

  const handleScheduleCreated = () => {
    toast({
      title: "Scan scheduled",
      description: "Your scan has been scheduled successfully",
    });
    setActiveTab("history");
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Port Scanner</h1>
          <p className="text-muted-foreground">
            Scan network hosts to detect open ports and services
          </p>
        </div>
      </div>

      <Tabs defaultValue="scan" value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="grid w-full max-w-md grid-cols-3 mb-6 bg-[#121620] border border-white/10">
          <TabsTrigger value="scan" className="data-[state=active]:bg-white/10">
            New Scan
          </TabsTrigger>
          <TabsTrigger value="history" className="data-[state=active]:bg-white/10">
            Scan History
          </TabsTrigger>
          <TabsTrigger value="schedule" className="data-[state=active]:bg-white/10">
            Schedule Scans
          </TabsTrigger>
        </TabsList>
        
        <TabsContent value="scan" className="animate-fade-in">
          <Card className="security-card">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center">
                <Network className="mr-2 h-5 w-5 text-security-blue animate-glow-pulse" />
                New Scan
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ScanForm onStartScan={handleStartScan} />
              
              {currentScan && (
                <ScanResults 
                  target={currentScan.target} 
                  profile={currentScan.profile} 
                />
              )}
            </CardContent>
          </Card>
        </TabsContent>
        
        <TabsContent value="history" className="animate-fade-in">
          <Card className="security-card">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center">
                  <Fingerprint className="mr-2 h-5 w-5 text-security-blue animate-glow-pulse" />
                  Recent Scans
                </CardTitle>
                {scanHistory.length > 0 && (
                  <Button
                    variant="ghost" 
                    size="sm" 
                    onClick={handleClearHistory}
                    className="h-8 px-2 hover:bg-white/10"
                  >
                    <RefreshCcw className="h-3.5 w-3.5" />
                    <span className="sr-only">Clear history</span>
                  </Button>
                )}
              </div>
            </CardHeader>
            <CardContent>
              {scanHistory.length > 0 ? (
                <div className="space-y-3">
                  {scanHistory.map((scan) => (
                    <div
                      key={scan.id}
                      className="flex items-center gap-3 rounded-md border border-white/10 p-3 text-sm hover:bg-white/5 transition-colors cursor-pointer animate-hover-rise"
                      onClick={() => {
                        setCurrentScan({
                          target: scan.target,
                          profile: scan.profile,
                          command: `nmap ${scan.profile === "ping" ? "-sP" : "-sV"} ${scan.target}`
                        });
                        setActiveTab("scan");
                      }}
                    >
                      <div className={`rounded-full p-1 ${
                        scan.status === "completed" ? "bg-green-100/10" : "bg-red-100/10"
                      }`}>
                        <Shield className={`h-4 w-4 ${
                          scan.status === "completed" ? "text-green-500" : "text-red-500"
                        }`} />
                      </div>
                      <div className="flex flex-col flex-1 min-w-0">
                        <span className="font-medium truncate">{scan.target}</span>
                        <span className="text-xs text-muted-foreground">{scan.profile}</span>
                      </div>
                      <div className="text-right text-xs text-muted-foreground">
                        {scan.timestamp.toLocaleTimeString()}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="flex flex-col items-center justify-center py-8 text-center">
                  <Shield className="h-10 w-10 text-muted-foreground mb-3" />
                  <h3 className="text-sm font-medium">No recent scans</h3>
                  <p className="text-xs text-muted-foreground mt-1">
                    Your scan history will appear here
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          <Card className="security-card mt-6">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center">
                <CalendarClock className="mr-2 h-5 w-5 text-security-blue animate-glow-pulse" />
                Recently Scheduled Scans
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {(() => {
                  const scheduledScans = JSON.parse(localStorage.getItem("scheduledScans") || "[]");
                  if (scheduledScans.length === 0) {
                    return (
                      <div className="flex flex-col items-center justify-center py-8 text-center">
                        <CalendarClock className="h-10 w-10 text-muted-foreground mb-3" />
                        <h3 className="text-sm font-medium">No scheduled scans</h3>
                        <p className="text-xs text-muted-foreground mt-1 mb-4">
                          Schedule automated scans to run at specific times
                        </p>
                        <Button 
                          onClick={() => setActiveTab("schedule")}
                          className="bg-[#121620] border border-white/10 hover:bg-white/10"
                        >
                          <CalendarClock className="mr-2 h-4 w-4" />
                          Schedule a Scan
                        </Button>
                      </div>
                    );
                  }

                  return scheduledScans.slice(0, 3).map((scan: {id:string; name:string; profile:string; target:string; status:string}) => (
                    <div 
                      key={scan.id}
                      className="schedule-item animate-hover-rise flex justify-between items-center"
                      onClick={() => setActiveTab("schedule")}
                    >
                      <div className="flex items-center gap-3">
                        <div className={`rounded-full p-1 ${
                          scan.status === "active" ? "bg-security-blue/10" : "bg-gray-500/10"
                        }`}>
                          <CalendarClock className={`h-4 w-4 ${
                            scan.status === "active" ? "text-security-blue" : "text-gray-500"
                          }`} />
                        </div>
                        <div>
                          <div className="font-medium">{scan.name}</div>
                          <div className="text-xs text-muted-foreground">
                            {scan.target} • {scan.profile}
                          </div>
                        </div>
                      </div>
                      <div className={`status-badge ${
                        scan.status === "active" ? "status-badge-active" : "status-badge-inactive"
                      }`}>
                        {scan.status === "active" ? "Active" : "Inactive"}
                      </div>
                    </div>
                  ));
                })()}
                
                {JSON.parse(localStorage.getItem("scheduledScans") || "[]").length > 0 && (
                  <div className="flex justify-center mt-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setActiveTab("schedule")}
                      className="border-white/10 hover:bg-white/10 text-xs"
                    >
                      View All Scheduled Scans
                    </Button>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        </TabsContent>
        
        <TabsContent value="schedule" className="animate-fade-in">
          <Card className="security-card">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center">
                <CalendarClock className="mr-2 h-5 w-5 text-security-blue animate-glow-pulse" />
                Create Scan Schedule
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ScheduleForm onScheduleCreated={handleScheduleCreated} />
            </CardContent>
          </Card>
          
          <Card className="security-card mt-6">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center">
                <CalendarClock className="mr-2 h-5 w-5 text-security-blue animate-glow-pulse" />
                Scheduled Scans
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ScheduledScans />
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
