
import React, { useState } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { History, Network, ArrowRight, Download, Laptop, Wifi, RefreshCw, Clock } from "lucide-react";
import { format } from "date-fns";

// Define interfaces
interface NetworkChange {
  id: string;
  timestamp: Date;
  interface: string;
  method: 'manual' | 'scheduled' | 'random';
  beforeIP: string;
  afterIP: string;
  beforeMAC: string;
  afterMAC: string;
}

export const NetworkHistoryPanel = () => {
  // Mock data for network changes
  const [changes, setChanges] = useState<NetworkChange[]>([
    {
      id: '1',
      timestamp: new Date(Date.now() - 3600000), // 1 hour ago
      interface: 'eth0',
      method: 'manual',
      beforeIP: '192.168.1.100',
      afterIP: '192.168.1.150',
      beforeMAC: 'AA:BB:CC:DD:EE:FF',
      afterMAC: 'AA:BB:CC:DD:EE:FF'
    },
    {
      id: '2',
      timestamp: new Date(Date.now() - 7200000), // 2 hours ago
      interface: 'wlan0',
      method: 'random',
      beforeIP: '192.168.1.105',
      afterIP: '192.168.1.105',
      beforeMAC: 'FF:EE:DD:CC:BB:AA',
      afterMAC: 'FF:EE:DD:11:22:33'
    },
    {
      id: '3',
      timestamp: new Date(Date.now() - 86400000), // 1 day ago
      interface: 'eth0',
      method: 'scheduled',
      beforeIP: '192.168.1.50',
      afterIP: '192.168.1.100',
      beforeMAC: 'AA:BB:CC:DD:EE:FF',
      afterMAC: 'AA:BB:CC:DD:EE:FF'
    }
  ]);

  const getMethodIcon = (method: 'manual' | 'scheduled' | 'random') => {
    switch (method) {
      case 'manual':
        return <Laptop className="h-4 w-4 text-blue-400" />;
      case 'scheduled':
        return <Clock className="h-4 w-4 text-amber-400" />;
      case 'random':
        return <RefreshCw className="h-4 w-4 text-green-400" />;
    }
  };

  const getMethodLabel = (method: 'manual' | 'scheduled' | 'random') => {
    switch (method) {
      case 'manual':
        return 'Manual Change';
      case 'scheduled':
        return 'Scheduled Change';
      case 'random':
        return 'Random Change';
    }
  };

  // Function to export history as JSON
  const exportHistory = () => {
    const dataStr = JSON.stringify(changes, null, 2);
    const dataUri = 'data:application/json;charset=utf-8,'+ encodeURIComponent(dataStr);
    
    const exportFileDefaultName = `network-changes-${format(new Date(), 'yyyy-MM-dd')}.json`;
    
    const linkElement = document.createElement('a');
    linkElement.setAttribute('href', dataUri);
    linkElement.setAttribute('download', exportFileDefaultName);
    linkElement.click();
  };

  return (
    <Card className="shadow-md border-blue-900/20">
      <CardHeader className="bg-gradient-to-r from-blue-950/20 to-indigo-950/20 border-b border-blue-900/20">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="p-2 rounded-full bg-blue-950/40">
              <History className="h-5 w-5 text-blue-400" />
            </div>
            <div>
              <CardTitle>Network Change History</CardTitle>
              <CardDescription>Record of all network configuration changes</CardDescription>
            </div>
          </div>
          <Button variant="outline" size="sm" onClick={exportHistory}>
            <Download className="h-4 w-4 mr-2" />
            Export
          </Button>
        </div>
      </CardHeader>
      
      <CardContent className="p-0">
        <ScrollArea className="h-[490px] w-full">
          {changes.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full py-12 text-center text-muted-foreground">
              <History className="h-12 w-12 mb-4 opacity-20" />
              <p>No network changes have been recorded yet.</p>
              <p className="text-sm">Changes will appear here after modifying network settings.</p>
            </div>
          ) : (
            <div className="divide-y divide-border">
              {changes.map((change) => (
                <div key={change.id} className="p-4 hover:bg-muted/10">
                  <div className="flex justify-between items-start mb-2">
                    <div className="flex items-center gap-2">
                      {getMethodIcon(change.method)}
                      <span className="font-medium">{getMethodLabel(change.method)}</span>
                    </div>
                    <div className="text-xs text-muted-foreground">
                      {format(change.timestamp, 'MMM d, yyyy - h:mm a')}
                    </div>
                  </div>
                  
                  <div className="flex items-center gap-1 text-sm text-muted-foreground mb-3">
                    <Network className="h-3.5 w-3.5" />
                    <span>Interface: {change.interface}</span>
                  </div>
                  
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {change.beforeIP !== change.afterIP && (
                      <div className="space-y-1">
                        <Label className="text-xs">IP Address Change</Label>
                        <div className="flex items-center gap-2 text-sm">
                          <div className="font-mono bg-blue-950/30 px-2 py-1 rounded text-xs flex-1 truncate">
                            {change.beforeIP || 'None'}
                          </div>
                          <ArrowRight className="h-3.5 w-3.5 text-muted-foreground flex-shrink-0" />
                          <div className="font-mono bg-blue-950/30 px-2 py-1 rounded text-xs flex-1 truncate">
                            {change.afterIP || 'None'}
                          </div>
                        </div>
                      </div>
                    )}
                    
                    {change.beforeMAC !== change.afterMAC && (
                      <div className="space-y-1">
                        <Label className="text-xs">MAC Address Change</Label>
                        <div className="flex items-center gap-2 text-sm">
                          <div className="font-mono bg-blue-950/30 px-2 py-1 rounded text-xs flex-1 truncate">
                            {change.beforeMAC || 'None'}
                          </div>
                          <ArrowRight className="h-3.5 w-3.5 text-muted-foreground flex-shrink-0" />
                          <div className="font-mono bg-blue-950/30 px-2 py-1 rounded text-xs flex-1 truncate">
                            {change.afterMAC || 'None'}
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </ScrollArea>
      </CardContent>
    </Card>
  );
};
