
import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { 
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger
} from "@/components/ui/dropdown-menu";
import { useToast } from "@/hooks/use-toast";
import { 
  Search, 
  Network, 
  ChevronDown, 
  XCircle, 
  Wifi, 
  Zap, 
  ShieldAlert, 
  Timer, 
  RotateCw, 
  Footprints, 
  Locate, 
  Activity, 
  Shield,
  Globe,
  AlertTriangle,
  Scan,
  ServerCrash,
  Radio,
  Target,
  ChevronsUpDown,
  Router,
  Radar,
  Webhook
} from "lucide-react";

// Scan profiles with images and descriptions
const scanProfiles = [
  {
    id: "ping",
    name: "Ping scan",
    description: "Simple ping scan to check if host is alive",
    command: "nmap -sP",
    image: "/lovable-uploads/ee642962-349d-4186-850e-c6b58c6bb9ba.png",
    icon: Wifi
  },
  {
    id: "quick",
    name: "Quick scan",
    description: "Fast scan of common ports",
    command: "nmap -T4 -F",
    image: "/lovable-uploads/6f4c3763-3cb4-4861-8458-763d43fa51a1.png",
    icon: Zap
  },
  {
    id: "intense",
    name: "Intense scan",
    description: "Comprehensive scan of all TCP ports",
    command: "nmap -T4 -A -v",
    image: "/lovable-uploads/ad98c989-be92-4c70-9533-258f525c3c65.png",
    icon: ShieldAlert
  },
  {
    id: "udp",
    name: "Intense scan plus UDP",
    description: "Scans TCP and UDP ports",
    command: "nmap -sS -sU -T4 -A -v",
    image: "/lovable-uploads/ee642962-349d-4186-850e-c6b58c6bb9ba.png",
    icon: Globe
  },
  {
    id: "all-tcp",
    name: "Intense scan, all TCP ports",
    description: "Scans all 65535 TCP ports",
    command: "nmap -p 1-65535 -T4 -A -v",
    image: "/lovable-uploads/6f4c3763-3cb4-4861-8458-763d43fa51a1.png",
    icon: AlertTriangle
  },
  {
    id: "no-ping",
    name: "Intense scan, no ping",
    description: "Doesn't ping before scanning",
    command: "nmap -T4 -A -v -Pn",
    image: "/lovable-uploads/ad98c989-be92-4c70-9533-258f525c3c65.png",
    icon: Scan
  },
  {
    id: "quick-plus",
    name: "Quick scan plus",
    description: "Quick scan with more port coverage",
    command: "nmap -sV -T4 -O -F --version-light",
    image: "/lovable-uploads/ee642962-349d-4186-850e-c6b58c6bb9ba.png",
    icon: ServerCrash
  },
  {
    id: "quick-tracert",
    name: "Quick traceroute",
    description: "Quick scan with traceroute",
    command: "nmap -sn --traceroute",
    image: "/lovable-uploads/6f4c3763-3cb4-4861-8458-763d43fa51a1.png",
    icon: Router
  },
  {
    id: "regular",
    name: "Regular scan",
    description: "Standard scan with version detection",
    command: "nmap -sV",
    image: "/lovable-uploads/ad98c989-be92-4c70-9533-258f525c3c65.png",
    icon: Target
  },
  {
    id: "comprehensive",
    name: "Slow comprehensive scan",
    description: "In-depth scan with comprehensive tests",
    command: "nmap -sS -sU -T4 -A -v -PE -PP -PS80,443 -PA3389 -PU40125 -PY -g 53",
    image: "/lovable-uploads/ee642962-349d-4186-850e-c6b58c6bb9ba.png",
    icon: Radar
  },
];

export default function ScanForm({ onStartScan }: { onStartScan: (target: string, profile: string, command: string) => void }) {
  const [target, setTarget] = useState("");
  const [profile, setProfile] = useState(scanProfiles[0]);
  const [isScanning, setIsScanning] = useState(false);
  const { toast } = useToast();

  const handleStartScan = () => {
    if (!target) {
      toast({
        title: "Error",
        description: "Please enter a target IP address or hostname",
        variant: "destructive",
      });
      return;
    }

    setIsScanning(true);
    toast({
      title: "Scan started",
      description: `Starting ${profile.name} on ${target}`,
    });

    // Generate command
    const fullCommand = `${profile.command} ${target}`;
    
    // Call parent function to handle scan
    onStartScan(target, profile.id, fullCommand);
    
    // In a real app, this would come from the backend
    setTimeout(() => {
      setIsScanning(false);
    }, 3000);
  };

  const handleCancel = () => {
    setIsScanning(false);
    toast({
      title: "Scan cancelled",
      description: "The scan operation has been cancelled",
    });
  };

  const IconComponent = profile.icon;

  return (
    <div className="rounded-md border border-white/10 p-4 animate-fade-in bg-security-dark/50">
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label htmlFor="target" className="text-sm font-medium mb-1 block">
              Target:
            </label>
            <div className="relative">
              <Input
                id="target"
                placeholder="Enter IP address or hostname (e.g., 192.168.1.1)"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
                className="transition-all duration-300 focus:ring-2 focus:ring-security-blue bg-gray-800 border-white/10"
              />
              <div className="absolute right-3 top-1/2 transform -translate-y-1/2">
                {target && (
                  <XCircle
                    className="h-4 w-4 text-gray-400 cursor-pointer hover:text-gray-200 transition-colors"
                    onClick={() => setTarget("")}
                  />
                )}
              </div>
            </div>
          </div>
          <div>
            <label htmlFor="profile" className="text-sm font-medium mb-1 block">
              Profile:
            </label>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" className="w-full justify-between bg-gray-800 border-white/10 hover:bg-gray-700">
                  <span className="flex items-center gap-2">
                    <IconComponent className="h-4 w-4 text-security-blue animate-icon-bounce" />
                    {profile.name}
                  </span>
                  <ChevronDown className="h-4 w-4 opacity-50" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent
                className="w-60 bg-security-dark border border-white/10 max-h-72 overflow-y-auto" // Add max-height and overflow-y here for scroll
                align="end"
              >
                {scanProfiles.map((p) => {
                  const ProfileIcon = p.icon;
                  return (
                    <DropdownMenuItem
                      key={p.id}
                      onClick={() => setProfile(p)}
                      className="flex flex-row p-3 cursor-pointer hover:bg-white/10 transition-colors"
                    >
                      <div className="mr-3 flex-shrink-0 flex items-center justify-center">
                        <ProfileIcon className="w-5 h-5 text-security-blue" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-medium">{p.name}</p>
                        <p className="text-xs text-muted-foreground">{p.description}</p>
                      </div>
                      <div className="ml-3 flex-shrink-0">
                        <img 
                          src={p.image} 
                          alt={`${p.name} icon`} 
                          className="w-10 h-10 rounded bg-gray-800/50 object-cover border border-white/5"
                        />
                      </div>
                    </DropdownMenuItem>
                  );
                })}
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>

        <div className="border-t border-white/10 pt-4">
          <label className="text-sm font-medium mb-1 block">Command:</label>
          <div className="bg-gray-800 p-2 rounded-md font-mono text-sm overflow-x-auto border border-white/5">
            <code className="text-security-blue">{profile.command} <span className="text-green-400">{target}</span></code>
          </div>
        </div>

        <div className="flex justify-end space-x-3">
          {isScanning ? (
            <>
              <Button 
                variant="outline" 
                onClick={handleCancel}
                className="hover:bg-security-red/10 hover:text-security-red transition-colors border-white/10 bg-gray-800"
              >
                Cancel
              </Button>
              <Button disabled className="animate-pulse-glow bg-security-blue text-white">
                <div className="mr-2 h-4 w-4 animate-spin-slow">
                  <div className="h-full w-full rounded-full border-2 border-b-transparent border-white"></div>
                </div>
                Scanning...
              </Button>
            </>
          ) : (
            <Button 
              onClick={handleStartScan}
              className="bg-security-blue hover:bg-security-blue/90 text-white transition-colors animate-hover-rise"
            >
              <Search className="mr-2 h-4 w-4" />
              Start Scan
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
