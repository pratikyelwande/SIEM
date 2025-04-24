import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/use-toast";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Laptop, Wifi, Network, RefreshCw, Shield, Clock, ArrowRight, AlertTriangle, HelpCircle, RotateCw } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { Checkbox } from "@/components/ui/checkbox";

// Interfaces
interface NetworkInterface {
  id: string;
  name: string;
  type: 'ethernet' | 'wifi' | 'cellular';
  status: 'online' | 'offline';
  ipAddress: string;
  subnetMask: string;
  gateway: string;
  macAddress: string;
  dhcpEnabled: boolean;
}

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

export const NetworkConfigPanel = () => {
  const { toast } = useToast();
  const [isLoading, setIsLoading] = useState(true);
  const [interfaces, setInterfaces] = useState<NetworkInterface[]>([]);
  const [selectedInterface, setSelectedInterface] = useState<string>('');
  const [activeInterface, setActiveInterface] = useState<NetworkInterface | null>(null);
  
  // IP Address Configuration states
  const [ipAddress, setIpAddress] = useState('');
  const [subnetMask, setSubnetMask] = useState('');
  const [gateway, setGateway] = useState('');
  const [dhcpEnabled, setDhcpEnabled] = useState(true);
  const [ipChangeScheduled, setIpChangeScheduled] = useState(false);
  const [ipChangeInterval, setIpChangeInterval] = useState('30');
  
  // MAC Address Configuration states
  const [macAddress, setMacAddress] = useState('');
  const [randomizeMac, setRandomizeMac] = useState(false);
  const [macChangeInterval, setMacChangeInterval] = useState('0');
  const [vendorSpecific, setVendorSpecific] = useState(false);
  
  // Network changes history
  const [changes, setChanges] = useState<NetworkChange[]>([]);
  const [requiresAdmin, setRequiresAdmin] = useState(true);

  // Simulate fetching network interfaces
  useEffect(() => {
    const fetchNetworkInterfaces = async () => {
      try {
        // Simulating API call with timeout
        setTimeout(() => {
          const mockInterfaces: NetworkInterface[] = [
            {
              id: '1',
              name: 'eth0',
              type: 'ethernet',
              status: 'online',
              ipAddress: '192.168.1.100',
              subnetMask: '255.255.255.0',
              gateway: '192.168.1.1',
              macAddress: 'AA:BB:CC:DD:EE:FF',
              dhcpEnabled: true
            },
            {
              id: '2',
              name: 'wlan0',
              type: 'wifi',
              status: 'online',
              ipAddress: '192.168.1.105',
              subnetMask: '255.255.255.0',
              gateway: '192.168.1.1',
              macAddress: 'FF:EE:DD:CC:BB:AA',
              dhcpEnabled: true
            },
            {
              id: '3',
              name: 'usb0',
              type: 'cellular',
              status: 'offline',
              ipAddress: '',
              subnetMask: '',
              gateway: '',
              macAddress: '12:34:56:78:90:AB',
              dhcpEnabled: true
            }
          ];
          
          setInterfaces(mockInterfaces);
          setSelectedInterface(mockInterfaces[0].id);
          setActiveInterface(mockInterfaces[0]);
          
          // Set initial form values based on first interface
          setIpAddress(mockInterfaces[0].ipAddress);
          setSubnetMask(mockInterfaces[0].subnetMask);
          setGateway(mockInterfaces[0].gateway);
          setDhcpEnabled(mockInterfaces[0].dhcpEnabled);
          setMacAddress(mockInterfaces[0].macAddress);
          
          setIsLoading(false);
        }, 1500);
      } catch (error) {
        console.error('Error fetching network interfaces:', error);
        toast({
          variant: "destructive",
          title: "Error",
          description: "Failed to fetch network interfaces",
        });
        setIsLoading(false);
      }
    };

    fetchNetworkInterfaces();
  }, []);

  // Handle interface change
  const handleInterfaceChange = (interfaceId: string) => {
    const selected = interfaces.find(intf => intf.id === interfaceId);
    if (selected) {
      setSelectedInterface(interfaceId);
      setActiveInterface(selected);
      setIpAddress(selected.ipAddress);
      setSubnetMask(selected.subnetMask);
      setGateway(selected.gateway);
      setDhcpEnabled(selected.dhcpEnabled);
      setMacAddress(selected.macAddress);
    }
  };

  // Generate a random MAC address
  const generateRandomMAC = (vendorSpecific: boolean) => {
    let mac = '';
    
    if (vendorSpecific && activeInterface) {
      // Keep the first 3 bytes (vendor part) and randomize the rest
      const parts = activeInterface.macAddress.split(':');
      mac = `${parts[0]}:${parts[1]}:${parts[2]}:${
        Math.floor(Math.random() * 256).toString(16).padStart(2, '0')}:${
        Math.floor(Math.random() * 256).toString(16).padStart(2, '0')}:${
        Math.floor(Math.random() * 256).toString(16).padStart(2, '0')}`;
    } else {
      // Generate completely random MAC
      mac = Array.from(
        { length: 6 }, 
        () => Math.floor(Math.random() * 256).toString(16).padStart(2, '0')
      ).join(':');
    }
    
    return mac.toUpperCase();
  };

  // Apply network changes
  const applyChanges = () => {
    if (!activeInterface) return;

    setIsLoading(true);
    
    // Simulate API call with timeout
    setTimeout(() => {
      // Capture before state
      const beforeIP = activeInterface.ipAddress;
      const beforeMAC = activeInterface.macAddress;
      
      // Update the interface in our state
      const updatedInterfaces = interfaces.map(intf => {
        if (intf.id === selectedInterface) {
          return {
            ...intf,
            ipAddress: dhcpEnabled ? intf.ipAddress : ipAddress,
            subnetMask: dhcpEnabled ? intf.subnetMask : subnetMask,
            gateway: dhcpEnabled ? intf.gateway : gateway,
            macAddress: randomizeMac ? generateRandomMAC(vendorSpecific) : macAddress,
            dhcpEnabled
          };
        }
        return intf;
      });
      
      // Get the updated interface
      const updatedInterface = updatedInterfaces.find(intf => intf.id === selectedInterface);
      
      // Update states
      setInterfaces(updatedInterfaces);
      setActiveInterface(updatedInterface || null);
      
      if (updatedInterface) {
        setIpAddress(updatedInterface.ipAddress);
        setMacAddress(updatedInterface.macAddress);
        
        // Add to change history
        const newChange: NetworkChange = {
          id: Date.now().toString(),
          timestamp: new Date(),
          interface: updatedInterface.name,
          method: randomizeMac ? 'random' : 'manual',
          beforeIP,
          afterIP: updatedInterface.ipAddress,
          beforeMAC,
          afterMAC: updatedInterface.macAddress
        };
        
        setChanges(prev => [newChange, ...prev]);
      }
      
      setIsLoading(false);
      
      toast({
        title: "Network Configuration Updated",
        description: `${activeInterface.name} configuration has been updated.`,
      });
    }, 1500);
  };

  // Reset MAC address to default
  const resetMacToDefault = () => {
    setIsLoading(true);
    
    // Simulate API call with timeout
    setTimeout(() => {
      toast({
        title: "MAC Address Reset",
        description: "MAC address has been reset to hardware default.",
      });
      
      // In a real implementation, this would fetch the actual hardware MAC
      const defaultMac = "AA:BB:CC:DD:EE:FF";
      setMacAddress(defaultMac);
      
      // Add to change history
      if (activeInterface) {
        const newChange: NetworkChange = {
          id: Date.now().toString(),
          timestamp: new Date(),
          interface: activeInterface.name,
          method: 'manual',
          beforeIP: activeInterface.ipAddress,
          afterIP: activeInterface.ipAddress,
          beforeMAC: activeInterface.macAddress,
          afterMAC: defaultMac
        };
        
        setChanges(prev => [newChange, ...prev]);
      }
      
      setIsLoading(false);
    }, 1000);
  };

  return (
    <Card className="shadow-md border-blue-900/20">
      <CardHeader className="bg-gradient-to-r from-blue-950/20 to-indigo-950/20 border-b border-blue-900/20">
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-full bg-blue-950/40">
            <Network className="h-5 w-5 text-blue-400" />
          </div>
          <div>
            <CardTitle>Network Configuration</CardTitle>
            <CardDescription>Manage your network interfaces and settings</CardDescription>
          </div>
        </div>
      </CardHeader>
      
      <CardContent className="pt-6 space-y-6">
        {isLoading ? (
          /* Loading skeleton */
          <div className="space-y-6">
            <div className="space-y-2">
              <Skeleton className="h-5 w-32" />
              <Skeleton className="h-10 w-full" />
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Skeleton className="h-5 w-24" />
                <Skeleton className="h-20 w-full rounded-md" />
              </div>
              <div className="space-y-2">
                <Skeleton className="h-5 w-24" />
                <Skeleton className="h-20 w-full rounded-md" />
              </div>
            </div>
            
            <Skeleton className="h-10 w-full" />
          </div>
        ) : (
          <>
            {/* Interface Selector */}
            <div className="space-y-2">
              <div className="flex justify-between items-center">
                <Label htmlFor="interface-selector" className="text-sm font-medium">
                  Network Interface
                </Label>
                
                {requiresAdmin && (
                  <div className="flex items-center gap-1 px-2 py-1 bg-amber-950 border border-amber-900/30 rounded text-amber-500 text-xs">
                    <AlertTriangle className="h-3 w-3" />
                    <span>Requires Admin Privileges</span>
                  </div>
                )}
              </div>
              
              <Select value={selectedInterface} onValueChange={handleInterfaceChange}>
                <SelectTrigger id="interface-selector" className="w-full">
                  <SelectValue placeholder="Select interface" />
                </SelectTrigger>
                <SelectContent>
                  {interfaces.map(intf => (
                    <SelectItem key={intf.id} value={intf.id}>
                      <div className="flex items-center gap-2">
                        {intf.type === 'ethernet' && <Laptop className="h-4 w-4" />}
                        {intf.type === 'wifi' && <Wifi className="h-4 w-4" />}
                        {intf.type === 'cellular' && <Network className="h-4 w-4" />}
                        <span>{intf.name}</span>
                        <span className={`ml-1 text-xs px-1.5 py-0.5 rounded-full ${intf.status === 'online' ? 'bg-green-500/20 text-green-500' : 'bg-gray-500/20 text-gray-500'}`}>
                          {intf.status}
                        </span>
                      </div>
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {activeInterface && (
              <div className="py-2 px-3 bg-blue-950/20 border border-blue-900/20 rounded-md">
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground">Current IP</div>
                    <div className="font-mono text-sm">{activeInterface.ipAddress}</div>
                  </div>
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground">Current MAC</div>
                    <div className="font-mono text-sm">{activeInterface.macAddress}</div>
                  </div>
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground">Subnet Mask</div>
                    <div className="font-mono text-sm">{activeInterface.subnetMask}</div>
                  </div>
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground">Gateway</div>
                    <div className="font-mono text-sm">{activeInterface.gateway}</div>
                  </div>
                </div>
              </div>
            )}

            <Tabs defaultValue="ip" className="w-full">
              <TabsList className="w-full">
                <TabsTrigger value="ip" className="flex-1">IP Configuration</TabsTrigger>
                <TabsTrigger value="mac" className="flex-1">MAC Configuration</TabsTrigger>
              </TabsList>

              <TabsContent value="ip" className="mt-4 space-y-4">
                <div className="flex items-center justify-between">
                  <Label htmlFor="dhcp-toggle" className="cursor-pointer">
                    DHCP Enabled
                  </Label>
                  <Switch 
                    id="dhcp-toggle" 
                    checked={dhcpEnabled} 
                    onCheckedChange={setDhcpEnabled}
                  />
                </div>

                <div className="space-y-4">
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="ip-address">IP Address</Label>
                      <Input 
                        id="ip-address" 
                        value={ipAddress} 
                        onChange={(e) => setIpAddress(e.target.value)} 
                        disabled={dhcpEnabled} 
                        placeholder="e.g. 192.168.1.100"
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="subnet-mask">Subnet Mask</Label>
                      <Input 
                        id="subnet-mask" 
                        value={subnetMask} 
                        onChange={(e) => setSubnetMask(e.target.value)} 
                        disabled={dhcpEnabled} 
                        placeholder="e.g. 255.255.255.0"
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="gateway">Gateway</Label>
                      <Input 
                        id="gateway" 
                        value={gateway} 
                        onChange={(e) => setGateway(e.target.value)} 
                        disabled={dhcpEnabled} 
                        placeholder="e.g. 192.168.1.1"
                      />
                    </div>
                  </div>

                  <div className="p-4 bg-blue-950/10 rounded-md border border-blue-900/20">
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <Clock className="h-4 w-4 text-blue-400" />
                        <Label className="cursor-pointer">Scheduled IP Change</Label>
                      </div>
                      <Switch 
                        checked={ipChangeScheduled} 
                        onCheckedChange={setIpChangeScheduled}
                      />
                    </div>

                    {ipChangeScheduled && (
                      <div className="space-y-2">
                        <Label htmlFor="ip-change-interval">Change Interval</Label>
                        <Select 
                          value={ipChangeInterval} 
                          onValueChange={setIpChangeInterval}
                          disabled={!ipChangeScheduled}
                        >
                          <SelectTrigger id="ip-change-interval">
                            <SelectValue placeholder="Select interval" />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="5">Every 5 minutes</SelectItem>
                            <SelectItem value="15">Every 15 minutes</SelectItem>
                            <SelectItem value="30">Every 30 minutes</SelectItem>
                            <SelectItem value="60">Every hour</SelectItem>
                          </SelectContent>
                        </Select>
                        <p className="text-xs text-muted-foreground mt-1">
                          Your IP address will be automatically changed based on the selected interval.
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              </TabsContent>

              <TabsContent value="mac" className="mt-4 space-y-4">
                <div className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="mac-address">MAC Address</Label>
                    <div className="flex gap-2">
                      <Input 
                        id="mac-address" 
                        value={macAddress} 
                        onChange={(e) => setMacAddress(e.target.value)} 
                        placeholder="e.g. AA:BB:CC:DD:EE:FF"
                        disabled={randomizeMac}
                        className="flex-1"
                      />
                      <Button 
                        variant="outline" 
                        size="icon" 
                        onClick={resetMacToDefault}
                        disabled={randomizeMac}
                        className="shrink-0"
                      >
                        <RotateCw className="h-4 w-4" />
                      </Button>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      Input should follow the format XX:XX:XX:XX:XX:XX
                    </p>
                  </div>

                  <div className="p-4 bg-blue-950/10 rounded-md border border-blue-900/20">
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <RefreshCw className="h-4 w-4 text-blue-400" />
                        <Label className="cursor-pointer">Randomize MAC Address</Label>
                      </div>
                      <Switch 
                        checked={randomizeMac} 
                        onCheckedChange={setRandomizeMac}
                      />
                    </div>

                    {randomizeMac && (
                      <div className="space-y-4">
                        <div className="space-y-2">
                          <Label htmlFor="mac-change-interval">Change Interval</Label>
                          <Select 
                            value={macChangeInterval} 
                            onValueChange={setMacChangeInterval}
                          >
                            <SelectTrigger id="mac-change-interval">
                              <SelectValue placeholder="Select interval" />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="0">One-time change</SelectItem>
                              <SelectItem value="15">Every 15 minutes</SelectItem>
                              <SelectItem value="60">Every hour</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>

                        <div className="flex items-center space-x-2">
                          <Checkbox 
                            id="vendor-specific" 
                            checked={vendorSpecific}
                            onCheckedChange={(checked) => setVendorSpecific(checked === true)}
                          />
                          <div className="grid gap-1.5 leading-none">
                            <Label htmlFor="vendor-specific">
                              Vendor-specific randomization
                            </Label>
                            <p className="text-xs text-muted-foreground">
                              Keeps OUI (first 3 bytes) intact for hardware compatibility
                            </p>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </TabsContent>
            </Tabs>

            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button className="w-full mt-2">
                  Apply Network Changes
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Confirm Network Changes</AlertDialogTitle>
                  <AlertDialogDescription>
                    You are about to modify network configuration for <span className="font-semibold">{activeInterface?.name}</span>. 
                    This action might temporarily disrupt your network connectivity.
                    
                    {(ipChangeScheduled || randomizeMac) && (
                      <div className="mt-2 p-2 bg-yellow-500/10 border border-yellow-500/20 rounded-md text-yellow-500">
                        <AlertTriangle className="h-4 w-4 inline-block mr-1" />
                        <span>You have enabled automatic network changes that may periodically disrupt connectivity.</span>
                      </div>
                    )}
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                  <AlertDialogAction onClick={applyChanges}>Continue</AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </>
        )}
      </CardContent>
    </Card>
  );
};
