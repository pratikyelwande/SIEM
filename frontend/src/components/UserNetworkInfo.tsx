
import React, { useState, useEffect } from "react";
import { Globe, Wifi } from "lucide-react";
import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";

const UserNetworkInfo = () => {
  const [privateIp, setPrivateIp] = useState<string>("Loading...");
  const [publicIp, setPublicIp] = useState<string>("Loading...");
  const [macAddress, setMacAddress] = useState<string>("Loading...");
  const [isVisible, setIsVisible] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  useEffect(() => {
    const fetchPublicIp = async () => {
      try {
        const response = await fetch('https://api.ipify.org?format=json');
        const data = await response.json();
        setPublicIp(data.ip);
      } catch (error) {
        console.error("Error fetching public IP:", error);
        setPublicIp("Unavailable");
      }
    };

    const fetchIpAddresses = async () => {
      try {
        // Simulate fetching private IP and MAC (in a real app you'd use actual method)
        setTimeout(() => {
          setPrivateIp("192.168.1.105");
          setMacAddress("A1:B2:C3:D4:E5:F6");
          
          // Fetch public IP
          fetchPublicIp();

          setIsLoading(false);
          
          // Add a small delay before showing the component with animation
          setTimeout(() => {
            setIsVisible(true);
          }, 200);
        }, 1000);
      } catch (error) {
        console.error("Error fetching IP addresses:", error);
        setPrivateIp("Unavailable");
        setPublicIp("Unavailable");
        setMacAddress("Unavailable");
        setIsLoading(false);
        setIsVisible(true);
      }
    };

    fetchIpAddresses();
  }, []);

  return (
    <div 
      className={cn(
        "flex items-center gap-4 px-4 py-2 bg-[#121620] rounded-md border border-white/10",
        "transition-all duration-500",
        isVisible ? "opacity-100 translate-y-0" : "opacity-0 translate-y-2"
      )}
    >
      <div className="flex items-center gap-2">
        <Wifi className="h-4 w-4 text-security-blue animate-pulse-glow" />
        <span className="text-xs text-muted-foreground">Private IP:</span>
        {isLoading ? (
          <Skeleton className="h-4 w-16" />
        ) : (
          <span className="text-xs font-medium animate-fade-in">{privateIp}</span>
        )}
      </div>
      <div className="h-4 w-px bg-white/10" />
      <div className="flex items-center gap-2">
        <Globe className="h-4 w-4 text-security-blue animate-pulse-glow" />
        <span className="text-xs text-muted-foreground">Public IP:</span>
        {isLoading ? (
          <Skeleton className="h-4 w-16" />
        ) : (
          <span className="text-xs font-medium animate-fade-in">{publicIp}</span>
        )}
      </div>
      <div className="h-4 w-px bg-white/10" />
      <div className="flex items-center gap-2">
        <Wifi className="h-4 w-4 text-security-blue animate-pulse-glow" />
        <span className="text-xs text-muted-foreground">MAC:</span>
        {isLoading ? (
          <Skeleton className="h-4 w-24" />
        ) : (
          <span className="text-xs font-medium animate-fade-in">{macAddress}</span>
        )}
      </div>
    </div>
  );
};

export default UserNetworkInfo;
