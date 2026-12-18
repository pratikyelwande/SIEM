
import React from 'react';
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { format } from "date-fns";
import { Info, AlertTriangle, AlertOctagon, Clock, User, Server, Hash } from "lucide-react";

// Severity icon mapping
const SeverityIcon = ({ severity }: { severity: string }) => {
  switch (severity) {
    case 'info':
      return <Info className="h-4 w-4 text-blue-500" />;
    case 'warning':
      return <AlertTriangle className="h-4 w-4 text-yellow-500" />;
    case 'error':
      return <AlertOctagon className="h-4 w-4 text-red-500" />;
    default:
      return <Info className="h-4 w-4 text-blue-500" />;
  }
};

interface LogDetailViewProps {
  log: { severity:string; message:string; timestamp:Date; source:string; sourceIp:string; id:string; details:object };
}

export const LogDetailView = ({ log }: LogDetailViewProps) => {
  return (
    <div className="space-y-4">
      <div className="flex items-start gap-2">
        <SeverityIcon severity={log.severity} />
        <div>
          <h3 className="text-lg font-medium">{log.message}</h3>
          <p className="text-sm text-muted-foreground">
            <Clock className="inline h-3 w-3 mr-1" /> {format(log.timestamp, "MMM d, yyyy HH:mm:ss")}
          </p>
        </div>
      </div>

      <Tabs defaultValue="structured">
        <TabsList className="grid w-full grid-cols-2">
          <TabsTrigger value="structured">Structured</TabsTrigger>
          <TabsTrigger value="raw">Raw Log</TabsTrigger>
        </TabsList>
        
        <TabsContent value="structured" className="space-y-4 py-2">
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-2">
              <div className="text-xs text-muted-foreground uppercase">Source</div>
              <div className="flex items-center gap-2">
                <Server className="h-4 w-4 text-blue-500" />
                <Badge variant="outline">{log.source}</Badge>
              </div>
            </div>
            
            <div className="space-y-2">
              <div className="text-xs text-muted-foreground uppercase">Severity</div>
              <div className="flex items-center gap-2">
                <SeverityIcon severity={log.severity} />
                <span className="capitalize">{log.severity}</span>
              </div>
            </div>
            
            <div className="space-y-2">
              <div className="text-xs text-muted-foreground uppercase">Source IP</div>
              <div className="font-mono text-sm">{log.sourceIp}</div>
            </div>
            
            <div className="space-y-2">
              <div className="text-xs text-muted-foreground uppercase">Log ID</div>
              <div className="flex items-center gap-2">
                <Hash className="h-4 w-4 text-muted-foreground" />
                <span className="font-mono text-sm">{log.id}</span>
              </div>
            </div>
          </div>
          
          <div className="pt-2">
            <div className="text-xs text-muted-foreground uppercase mb-2">Details</div>
            <Card>
              <CardContent className="p-4 space-y-3">
                {Object.entries(log.details).map(([key, value]) => (
                  <div key={key} className="flex justify-between border-b border-white/5 pb-2 last:border-0 last:pb-0">
                    <span className="text-sm text-muted-foreground capitalize">{key.replace(/_/g, ' ')}</span>
                    <span className="text-sm font-mono">{String(value)}</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </TabsContent>
        
        <TabsContent value="raw">
          <Card>
            <CardContent className="p-4">
              <pre className="text-xs font-mono bg-[#121620] p-4 rounded overflow-auto max-h-96 whitespace-pre-wrap">
                {JSON.stringify(log, null, 2)}
              </pre>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
};
