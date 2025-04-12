
import React, { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Calendar, Clock, Edit, Eye, MoreHorizontal, Play, Power, Trash } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import ScheduleForm from "@/components/scan-scheduler/ScheduleForm";
import ScheduledScans from "@/components/scan-scheduler/ScheduledScans";

export default function ScanScheduler() {
  const { toast } = useToast();
  const [activeTab, setActiveTab] = useState("scheduled");

  const handleScheduleCreated = () => {
    toast({
      title: "Scan scheduled",
      description: "Your scan has been scheduled successfully",
    });
    setActiveTab("scheduled");
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Scan Scheduler</h1>
          <p className="text-muted-foreground">
            Schedule automated network scans to run at specific times
          </p>
        </div>
      </div>

      <Tabs defaultValue="create" value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="grid w-full max-w-md grid-cols-2 mb-6 bg-[#121620] border border-white/10">
          <TabsTrigger value="create" className="data-[state=active]:bg-white/10">
            Create Schedule
          </TabsTrigger>
          <TabsTrigger value="scheduled" className="data-[state=active]:bg-white/10">
            Scheduled Scans
          </TabsTrigger>
        </TabsList>
        
        <TabsContent value="create" className="animate-fade-in">
          <Card className="security-card">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center">
                <Calendar className="mr-2 h-5 w-5 text-security-blue animate-glow-pulse" />
                Create Scan Schedule
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ScheduleForm onScheduleCreated={handleScheduleCreated} />
            </CardContent>
          </Card>
        </TabsContent>
        
        <TabsContent value="scheduled" className="animate-fade-in">
          <Card className="security-card">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center">
                <Clock className="mr-2 h-5 w-5 text-security-blue animate-glow-pulse" />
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
