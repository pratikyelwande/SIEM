
import React from 'react';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Server, Plus, Database, Shield, Activity, CheckCircle2, XCircle } from "lucide-react";

// Mock data for log sources
const LOG_SOURCES = [
  { 
    id: "1", 
    name: "Firewall", 
    type: "Syslog", 
    status: "active", 
    lastSeen: "2 mins ago",
    logsPerMinute: 24
  },
  { 
    id: "2", 
    name: "Web Server", 
    type: "API", 
    status: "active", 
    lastSeen: "1 min ago",
    logsPerMinute: 42
  },
  { 
    id: "3", 
    name: "Database", 
    type: "Syslog", 
    status: "inactive", 
    lastSeen: "3 hours ago",
    logsPerMinute: 0 
  }
];

const LogSourcesPanel = () => {
  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="text-lg flex items-center">
          <Server className="mr-2 h-5 w-5" /> Log Sources
        </CardTitle>
        <CardDescription>
          Configure and manage log collection sources
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-3">
          <h3 className="text-sm font-medium">Active Sources</h3>
          {LOG_SOURCES.map(source => (
            <div 
              key={source.id} 
              className="flex items-start gap-3 p-2 rounded-md border border-white/5 hover:bg-[#0f1219] transition-colors"
            >
              <div className="mt-1">
                {source.type === "Syslog" ? (
                  <Activity className="h-4 w-4 text-blue-400" />
                ) : source.type === "API" ? (
                  <Shield className="h-4 w-4 text-green-400" />
                ) : (
                  <Database className="h-4 w-4 text-purple-400" />
                )}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium">{source.name}</p>
                  {source.status === "active" ? (
                    <Badge variant="outline" className="text-green-500 border-green-500/20 bg-green-500/10">
                      <CheckCircle2 className="mr-1 h-3 w-3" /> Active
                    </Badge>
                  ) : (
                    <Badge variant="outline" className="text-gray-500 border-gray-500/20">
                      <XCircle className="mr-1 h-3 w-3" /> Inactive
                    </Badge>
                  )}
                </div>
                <p className="text-xs text-muted-foreground truncate">
                  {source.type} • Last seen {source.lastSeen}
                </p>
                {source.status === "active" && (
                  <p className="text-xs text-muted-foreground">
                    ~{source.logsPerMinute} logs/min
                  </p>
                )}
              </div>
            </div>
          ))}
        </div>
        
        <div className="pt-2">
          <h3 className="text-sm font-medium mb-2">Add New Source</h3>
          <div className="space-y-2">
            <Input placeholder="Source name" />
            <Input placeholder="IP/Hostname" />
            <div className="flex space-x-2">
              <Button className="w-full" size="sm">
                <Plus className="mr-1 h-3 w-3" /> Add Source
              </Button>
            </div>
          </div>
        </div>
      </CardContent>
      <CardFooter className="flex justify-center border-t pt-4">
        <Button variant="outline" size="sm" className="w-full">
          Configure Data Retention
        </Button>
      </CardFooter>
    </Card>
  );
};

export { LogSourcesPanel };
