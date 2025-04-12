
import React, { useState, useEffect } from "react";
import { Laptop, Wifi } from "lucide-react";
import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";

const UserNetworkInfo = () => {
  const [ipAddress, setIpAddress] = useState<string>("Loading...");
  const [macAddress, setMacAddress] = useState<string>("Loading...");
  const [isVisible, setIsVisible] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  useEffect(() => {
    // Simulate fetching IP address (in a real app you'd use an API)
    const fetchIpAddress = async () => {
      try {
        // In production, you would use a real API like ipify
        // For demo purposes, we're using a placeholder IP
        setTimeout(() => {
          setIpAddress("192.168.1.105");
          // MAC addresses typically can't be fetched from browsers due to security restrictions
          // Using a placeholder MAC for demo
          setMacAddress("A1:B2:C3:D4:E5:F6");
          setIsLoading(false);
          
          // Add a small delay before showing the component with animation
          setTimeout(() => {
            setIsVisible(true);
          }, 200);
        }, 1000);
      } catch (error) {
        console.error("Error fetching IP address:", error);
        setIpAddress("Unavailable");
        setMacAddress("Unavailable");
        setIsLoading(false);
        setIsVisible(true);
      }
    };

    fetchIpAddress();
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
        <span className="text-xs text-muted-foreground">IP:</span>
        {isLoading ? (
          <Skeleton className="h-4 w-16" />
        ) : (
          <span className="text-xs font-medium animate-fade-in">{ipAddress}</span>
        )}
      </div>
      <div className="h-4 w-px bg-white/10" />
      <div className="flex items-center gap-2">
        <Laptop className="h-4 w-4 text-security-blue animate-glow-pulse" />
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
