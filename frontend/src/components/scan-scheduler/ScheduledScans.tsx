
import React, { useState, useEffect } from "react";
import { CalendarDays, Clock, RefreshCcw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { toast } from "@/hooks/use-toast";

// Define correct type for status
type ScanStatus = "active" | "inactive";

interface ScheduledScan {
  id: string;
  name: string;
  target: string;
  profile: string;
  scheduleType: string;
  status: ScanStatus; // Using the strict type here
  time?: string;
  day?: string;
  date?: string;
  cronExpression?: string;
  nextRun: string;
  created: string;
}

interface ScheduledScansProps {
  onEditScan?: (scan: ScheduledScan) => void;
}

const ScheduledScans: React.FC<ScheduledScansProps> = ({ onEditScan }) => {
  const [scans, setScans] = useState<ScheduledScan[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [scanToDelete, setScanToDelete] = useState<string | null>(null);
  
  useEffect(() => {
    const fetchScheduledScans = async () => {
      try {
        // Simulate API call with delay
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        // Example data - in a real app, this would be fetched from an API
        const mockScans: ScheduledScan[] = [
          {
            id: "1",
            name: "Weekly Network Scan",
            target: "192.168.1.0/24",
            profile: "Full port scan",
            scheduleType: "Weekly",
            status: "active",
            day: "Monday",
            time: "02:00 AM",
            nextRun: "2025-04-15 02:00 AM",
            created: "2025-04-01 10:23 AM"
          },
          {
            id: "2",
            name: "Daily Critical Services Check",
            target: "web-server.local",
            profile: "Common ports only",
            scheduleType: "Daily",
            status: "active",
            time: "06:00 AM",
            nextRun: "2025-04-12 06:00 AM",
            created: "2025-03-15 03:45 PM"
          },
          {
            id: "3",
            name: "Monthly Full Infrastructure Scan",
            target: "10.0.0.0/16",
            profile: "Comprehensive",
            scheduleType: "Monthly",
            status: "inactive",
            day: "1",
            time: "01:00 AM",
            nextRun: "2025-05-01 01:00 AM",
            created: "2025-01-30 11:20 AM"
          },
          {
            id: "4",
            name: "Custom External Scan",
            target: "external-api.example.com",
            profile: "Custom profile",
            scheduleType: "Custom",
            status: "active",
            cronExpression: "0 0 */3 * *",
            nextRun: "2025-04-14 12:00 AM",
            created: "2025-04-05 09:10 AM"
          }
        ];
        
        setScans(mockScans);
        setIsLoading(false);
      } catch (error) {
        console.error("Error fetching scheduled scans:", error);
        toast({
          variant: "destructive",
          title: "Failed to load scheduled scans",
          description: "Please try again later"
        });
        setIsLoading(false);
      }
    };
    
    fetchScheduledScans();
  }, []);
  
  const handleDeleteScan = async (scanId: string) => {
    try {
      // In a real app, this would call an API to delete the scan
      setScans(prevScans => prevScans.filter(scan => scan.id !== scanId));
      
      toast({
        title: "Scheduled scan deleted",
        description: "The scan has been removed from the schedule"
      });
      
      setScanToDelete(null);
    } catch (error) {
      toast({
        variant: "destructive",
        title: "Failed to delete scan",
        description: "Please try again later"
      });
    }
  };
  
  const toggleScanStatus = (scanId: string) => {
    setScans(prevScans => 
      prevScans.map(scan => 
        scan.id === scanId 
          ? { ...scan, status: scan.status === "active" ? "inactive" : "active" } 
          : scan
      )
    );
    
    const scan = scans.find(s => s.id === scanId);
    const newStatus = scan?.status === "active" ? "inactive" : "active";
    
    toast({
      title: `Scan ${newStatus === "active" ? "activated" : "deactivated"}`,
      description: `"${scan?.name}" is now ${newStatus}`
    });
  };
  
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">Scheduled Scans</h2>
        <Button variant="outline" size="sm" className="gap-1" onClick={() => setIsLoading(true)}>
          <RefreshCcw className="h-4 w-4" />
          Refresh
        </Button>
      </div>
      
      <div className="space-y-4">
        {isLoading ? (
          <div className="space-y-2">
            {[1, 2, 3].map(i => (
              <div key={i} className="schedule-item animate-pulse">
                <div className="h-6 w-2/3 bg-gray-700/30 rounded mb-2"></div>
                <div className="h-4 w-1/3 bg-gray-700/30 rounded mb-2"></div>
                <div className="h-4 w-1/4 bg-gray-700/30 rounded"></div>
              </div>
            ))}
          </div>
        ) : scans.length === 0 ? (
          <div className="text-center py-8 border border-dashed border-white/10 rounded-lg">
            <p className="text-muted-foreground">No scheduled scans found</p>
            <Button variant="link" className="mt-2">Create your first scheduled scan</Button>
          </div>
        ) : (
          scans.map(scan => (
            <div key={scan.id} className="schedule-item">
              <div className="flex items-center justify-between">
                <h3 className="font-medium">{scan.name}</h3>
                <div className={`status-badge ${scan.status === "active" ? "status-badge-active" : "status-badge-inactive"}`}>
                  {scan.status === "active" ? "Active" : "Inactive"}
                </div>
              </div>
              
              <div className="mt-2 text-sm text-muted-foreground">
                <p>Target: {scan.target}</p>
                <p>Profile: {scan.profile}</p>
              </div>
              
              <div className="mt-4 flex items-center gap-2 text-xs text-muted-foreground">
                {scan.scheduleType === "Custom" ? (
                  <div className="flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5" />
                    <span>{scan.cronExpression}</span>
                  </div>
                ) : (
                  <div className="flex items-center gap-1.5">
                    <CalendarDays className="h-3.5 w-3.5" />
                    <span>{scan.scheduleType}{scan.day ? ` (${scan.day})` : ""}{scan.time ? ` at ${scan.time}` : ""}</span>
                  </div>
                )}
              </div>
              
              <div className="mt-4 pt-3 border-t border-white/10 flex items-center justify-between">
                <div className="text-xs text-muted-foreground">
                  Next run: {scan.nextRun}
                </div>
                
                <div className="flex items-center gap-2">
                  <Button 
                    variant="ghost" 
                    size="sm"
                    onClick={() => toggleScanStatus(scan.id)}
                  >
                    {scan.status === "active" ? "Disable" : "Enable"}
                  </Button>
                  
                  {onEditScan && (
                    <Button 
                      variant="outline" 
                      size="sm"
                      onClick={() => onEditScan(scan)}
                    >
                      Edit
                    </Button>
                  )}
                  
                  <Dialog open={scanToDelete === scan.id} onOpenChange={(open) => !open && setScanToDelete(null)}>
                    <DialogTrigger asChild>
                      <Button 
                        variant="outline" 
                        size="icon"
                        className="text-red-500 hover:text-red-600 hover:bg-red-950/20 hover:border-red-800/30"
                        onClick={() => setScanToDelete(scan.id)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </DialogTrigger>
                    <DialogContent>
                      <DialogHeader>
                        <DialogTitle>Delete Scheduled Scan</DialogTitle>
                        <DialogDescription>
                          Are you sure you want to delete "{scan.name}"? This action cannot be undone.
                        </DialogDescription>
                      </DialogHeader>
                      <DialogFooter className="gap-2 sm:gap-0">
                        <Button variant="outline" onClick={() => setScanToDelete(null)}>
                          Cancel
                        </Button>
                        <Button 
                          variant="destructive" 
                          onClick={() => handleDeleteScan(scan.id)}
                        >
                          Delete
                        </Button>
                      </DialogFooter>
                    </DialogContent>
                  </Dialog>
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};

export default ScheduledScans;
