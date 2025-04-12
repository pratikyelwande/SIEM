
import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { useToast } from "@/components/ui/use-toast";
import { Laptop, Wifi, RefreshCw, Clock, CheckCircle, Loader2 } from "lucide-react";

export const NetworkSettings = () => {
  const { toast } = useToast();
  const [ipAddress, setIpAddress] = useState("192.168.1.105");
  const [macAddress, setMacAddress] = useState("A1:B2:C3:D4:E5:F6");
  const [newIpAddress, setNewIpAddress] = useState("");
  const [newMacAddress, setNewMacAddress] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [refreshInterval, setRefreshInterval] = useState("60");

  // Simulate refreshing network info
  const refreshNetworkInfo = () => {
    setIsLoading(true);
    
    // Simulate API call
    setTimeout(() => {
      // For demonstration purposes - in a real app, this would be from an actual scan
      const newIp = `192.168.1.${Math.floor(Math.random() * 254) + 1}`;
      const newMac = "A1:B2:C3:D4:E5:F6"; // MAC addresses don't typically change
      
      setIpAddress(newIp);
      setMacAddress(newMac);
      setIsLoading(false);
      
      toast({
        title: "Network Information Updated",
        description: `IP Address: ${newIp}`,
      });
    }, 1500);
  };

  // Handle manual IP/MAC change
  const handleNetworkChange = () => {
    setIsLoading(true);
    
    // Validate input (basic validation)
    let validIP = true;
    let validMAC = true;
    
    if (newIpAddress && !/^(\d{1,3}\.){3}\d{1,3}$/.test(newIpAddress)) {
      validIP = false;
    }
    
    if (newMacAddress && !/^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$/.test(newMacAddress)) {
      validMAC = false;
    }
    
    if (!validIP || !validMAC) {
      setIsLoading(false);
      toast({
        title: "Invalid Input",
        description: !validIP 
          ? "Please enter a valid IP address (e.g., 192.168.1.1)" 
          : "Please enter a valid MAC address (e.g., A1:B2:C3:D4:E5:F6)",
        variant: "destructive"
      });
      return;
    }
    
    // Simulate API call to change network settings
    setTimeout(() => {
      if (newIpAddress) setIpAddress(newIpAddress);
      if (newMacAddress) setMacAddress(newMacAddress);
      
      setNewIpAddress("");
      setNewMacAddress("");
      setIsLoading(false);
      
      toast({
        title: "Network Settings Updated",
        description: "Your network configuration has been changed successfully.",
      });
    }, 1500);
  };

  // Auto-refresh timer
  useEffect(() => {
    let timer: ReturnType<typeof setInterval>;
    
    if (autoRefresh) {
      timer = setInterval(() => {
        refreshNetworkInfo();
      }, parseInt(refreshInterval) * 1000);
      
      toast({
        title: "Auto-refresh Enabled",
        description: `Network information will refresh every ${refreshInterval} seconds.`,
      });
    }
    
    return () => {
      if (timer) clearInterval(timer);
    };
  }, [autoRefresh, refreshInterval]);

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center">
            <Wifi className="mr-2 h-5 w-5 text-security-blue" /> Network Information
          </CardTitle>
          <CardDescription>
            View and refresh your current network configuration
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label>Current IP Address</Label>
            <div className="flex items-center justify-between p-3 rounded-md bg-[#121620] border border-white/10">
              <div className="flex items-center">
                <Wifi className="mr-2 h-4 w-4 text-security-blue" />
                <span className="font-mono">{ipAddress}</span>
              </div>
              {isLoading ? (
                <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
              ) : (
                <CheckCircle className="h-4 w-4 text-green-500" />
              )}
            </div>
          </div>
          
          <div className="space-y-2">
            <Label>Current MAC Address</Label>
            <div className="flex items-center justify-between p-3 rounded-md bg-[#121620] border border-white/10">
              <div className="flex items-center">
                <Laptop className="mr-2 h-4 w-4 text-security-blue" />
                <span className="font-mono">{macAddress}</span>
              </div>
              {isLoading ? (
                <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
              ) : (
                <CheckCircle className="h-4 w-4 text-green-500" />
              )}
            </div>
          </div>
          
          <Button 
            onClick={refreshNetworkInfo} 
            className="w-full"
            disabled={isLoading}
          >
            {isLoading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Refreshing...
              </>
            ) : (
              <>
                <RefreshCw className="mr-2 h-4 w-4" /> Refresh Network Info
              </>
            )}
          </Button>
        </CardContent>
      </Card>
      
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center">
            <Laptop className="mr-2 h-5 w-5 text-security-blue" /> Change Network Settings
          </CardTitle>
          <CardDescription>
            Manually change your IP and MAC address
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="new-ip">New IP Address</Label>
            <Input
              id="new-ip"
              placeholder="e.g., 192.168.1.10"
              value={newIpAddress}
              onChange={(e) => setNewIpAddress(e.target.value)}
            />
          </div>
          
          <div className="space-y-2">
            <Label htmlFor="new-mac">New MAC Address</Label>
            <Input
              id="new-mac"
              placeholder="e.g., A1:B2:C3:D4:E5:F6"
              value={newMacAddress}
              onChange={(e) => setNewMacAddress(e.target.value)}
            />
          </div>
          
          <Button 
            onClick={handleNetworkChange} 
            className="w-full"
            disabled={isLoading || (!newIpAddress && !newMacAddress)}
          >
            {isLoading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Applying Changes...
              </>
            ) : (
              "Apply Changes"
            )}
          </Button>
          
          <div className="pt-2 space-y-4">
            <div className="flex items-center justify-between">
              <div className="space-y-0.5">
                <Label htmlFor="auto-refresh">Auto-refresh</Label>
                <p className="text-xs text-muted-foreground">
                  Periodically check for network changes
                </p>
              </div>
              <Switch
                id="auto-refresh"
                checked={autoRefresh}
                onCheckedChange={setAutoRefresh}
              />
            </div>
            
            {autoRefresh && (
              <div className="space-y-2">
                <Label htmlFor="refresh-interval">Refresh Interval (seconds)</Label>
                <Select
                  value={refreshInterval}
                  onValueChange={setRefreshInterval}
                >
                  <SelectTrigger id="refresh-interval">
                    <SelectValue placeholder="Select interval" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="30">30 seconds</SelectItem>
                    <SelectItem value="60">1 minute</SelectItem>
                    <SelectItem value="300">5 minutes</SelectItem>
                    <SelectItem value="600">10 minutes</SelectItem>
                  </SelectContent>
                </Select>
                
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Clock className="h-4 w-4" />
                  Next refresh in: {refreshInterval} seconds
                </div>
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
};
