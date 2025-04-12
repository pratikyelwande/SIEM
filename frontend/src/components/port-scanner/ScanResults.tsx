
import React, { useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Button } from "@/components/ui/button";
import { 
  Network, 
  Server, 
  Layers, 
  FileText, 
  BarChart3, 
  Copy, 
  Download, 
  CheckCircle
} from "lucide-react";
import { useToast } from "@/hooks/use-toast";

// Mock scan result data
const mockScanResult = {
  host: "192.168.1.1",
  status: "up",
  osDetails: "Linux 4.15 - 5.6",
  latency: "0.019s",
  ports: [
    { port: 22, state: "open", service: "ssh", version: "OpenSSH 8.2p1 Ubuntu" },
    { port: 80, state: "open", service: "http", version: "Apache httpd 2.4.41" },
    { port: 443, state: "open", service: "https", version: "Apache httpd 2.4.41" },
    { port: 3306, state: "filtered", service: "mysql", version: "" },
  ],
  traceroute: [
    { hop: 1, ip: "192.168.1.1", hostname: "router.local", time: "1.23ms" },
    { hop: 2, ip: "10.0.0.1", hostname: "isp-gateway", time: "5.67ms" },
    { hop: 3, ip: "172.16.0.1", hostname: "", time: "15.89ms" },
  ],
};

const NetworkTopology = () => {
  return (
    <div className="relative h-[500px] w-full flex items-center justify-center">
      <div className="absolute w-[400px] h-[400px] border border-gray-200 rounded-full opacity-20"></div>
      <div className="absolute w-[300px] h-[300px] border border-gray-200 rounded-full opacity-30"></div>
      <div className="absolute w-[200px] h-[200px] border border-gray-200 rounded-full opacity-40"></div>
      
      {/* Center node (localhost) */}
      <div className="absolute transform -translate-x-1/2 -translate-y-1/2 z-10">
        <div className="bg-black rounded-full w-8 h-8 flex items-center justify-center text-white text-xs">
          <span className="animate-fade-in">localhost</span>
        </div>
      </div>
      
      {/* Target nodes */}
      <div className="absolute top-[160px] right-[90px] transform -translate-x-1/2 -translate-y-1/2 z-20 animate-fade-in" style={{ animationDelay: "0.2s" }}>
        <div className="bg-security-green rounded-full w-8 h-8 flex items-center justify-center text-white">
          <Server className="w-4 h-4" />
        </div>
        <div className="mt-1 text-xs font-medium text-center">192.168.1.1</div>
        <div className="absolute left-[-40px] top-[4px] w-[100px] h-[1px] bg-security-blue transform -rotate-45"></div>
      </div>
      
      <div className="absolute top-[100px] right-[160px] transform -translate-x-1/2 -translate-y-1/2 z-20 animate-fade-in" style={{ animationDelay: "0.3s" }}>
        <div className="bg-white border-2 border-gray-300 rounded-full w-8 h-8 flex items-center justify-center">
          <Network className="w-4 h-4" />
        </div>
        <div className="mt-1 text-xs font-medium text-center">10.0.0.1</div>
        <div className="absolute left-[-30px] top-[4px] w-[60px] h-[1px] bg-security-blue transform -rotate-30"></div>
      </div>
      
      <div className="absolute top-[200px] right-[200px] transform -translate-x-1/2 -translate-y-1/2 z-20 animate-fade-in" style={{ animationDelay: "0.4s" }}>
        <div className="bg-white border-2 border-gray-300 rounded-full w-8 h-8 flex items-center justify-center">
          <Network className="w-4 h-4" />
        </div>
        <div className="mt-1 text-xs font-medium text-center">172.16.0.1</div>
        <div className="absolute left-[-20px] top-[4px] w-[50px] h-[1px] bg-security-blue"></div>
      </div>
      
      {/* Animated pulse rings */}
      <div className="absolute w-[100px] h-[100px] rounded-full bg-security-blue/5 animate-network-pulse"></div>
    </div>
  );
};

export default function ScanResults({ target, profile }: { target: string; profile: string }) {
  const [activeTab, setActiveTab] = useState("output");
  const [copied, setCopied] = useState(false);
  const { toast } = useToast();

  const handleCopyOutput = () => {
    // In a real app, this would copy the actual output
    navigator.clipboard.writeText(`nmap scan report for ${target}\nHost is up (0.019s latency).\nNot shown: 997 closed ports\nPORT     STATE    SERVICE     VERSION\n22/tcp   open     ssh         OpenSSH 8.2p1 Ubuntu\n80/tcp   open     http        Apache httpd 2.4.41\n443/tcp  open     https       Apache httpd 2.4.41\n3306/tcp filtered mysql`);
    
    setCopied(true);
    toast({
      title: "Copied to clipboard",
      description: "Scan results copied to clipboard"
    });
    
    setTimeout(() => {
      setCopied(false);
    }, 2000);
  };

  const handleDownload = () => {
    // In a real app, this would download the actual results
    toast({
      title: "Download started",
      description: "Scan results are being downloaded"
    });
  };

  return (
    <Card className="mt-6 animate-fade-in border">
      <Tabs defaultValue="output" value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="grid grid-cols-5 bg-muted border-b rounded-t-md rounded-b-none">
          <TabsTrigger value="output" className="flex items-center gap-2">
            <FileText className="h-4 w-4" /> Nmap Output
          </TabsTrigger>
          <TabsTrigger value="ports" className="flex items-center gap-2">
            <Server className="h-4 w-4" /> Ports / Hosts
          </TabsTrigger>
          <TabsTrigger value="topology" className="flex items-center gap-2">
            <Network className="h-4 w-4" /> Topology
          </TabsTrigger>
          <TabsTrigger value="details" className="flex items-center gap-2">
            <Layers className="h-4 w-4" /> Host Details
          </TabsTrigger>
          <TabsTrigger value="scans" className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4" /> Scans
          </TabsTrigger>
        </TabsList>

        <TabsContent value="output" className="p-0">
          <div className="flex justify-between items-center p-3 border-b bg-muted/50">
            <h3 className="text-sm font-medium">
              Scan results for <span className="font-mono">{target}</span> using {profile} profile
            </h3>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={handleCopyOutput}>
                {copied ? (
                  <>
                    <CheckCircle className="h-3.5 w-3.5 mr-1.5 text-green-500" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5 mr-1.5" />
                    Copy
                  </>
                )}
              </Button>
              <Button variant="outline" size="sm" onClick={handleDownload}>
                <Download className="h-3.5 w-3.5 mr-1.5" />
                Download
              </Button>
            </div>
          </div>
          <ScrollArea className="h-[400px]">
            <div className="p-4 font-mono text-sm whitespace-pre bg-black text-green-400 animate-fade-in">
              <div>Starting Nmap 7.92 ( https://nmap.org ) at 2025-04-09 18:31 Eastern Daylight Time</div>
              <div>Nmap scan report for {target}</div>
              <div>Host is up (0.019s latency).</div>
              <div>Not shown: 997 closed tcp ports (reset)</div>
              <div>&nbsp;</div>
              <div>PORT     STATE    SERVICE     VERSION</div>
              <div>22/tcp   open     ssh         OpenSSH 8.2p1 Ubuntu</div>
              <div>80/tcp   open     http        Apache httpd 2.4.41</div>
              <div>443/tcp  open     https       Apache httpd 2.4.41</div>
              <div>3306/tcp filtered mysql</div>
              <div>&nbsp;</div>
              <div>Service Info: OS: Linux; CPE: cpe:/o:linux:linux_kernel</div>
              <div>&nbsp;</div>
              <div>OS and Service detection performed. Please report any incorrect results at https://nmap.org/submit/.</div>
              <div>Nmap done: 1 IP address (1 host up) scanned in 17.15 seconds</div>
            </div>
          </ScrollArea>
        </TabsContent>

        <TabsContent value="ports" className="p-4">
          <div className="overflow-x-auto animate-fade-in">
            <table className="w-full border-collapse">
              <thead>
                <tr className="border-b bg-muted/50">
                  <th className="px-4 py-2 text-left">Port</th>
                  <th className="px-4 py-2 text-left">State</th>
                  <th className="px-4 py-2 text-left">Service</th>
                  <th className="px-4 py-2 text-left">Version</th>
                </tr>
              </thead>
              <tbody>
                {mockScanResult.ports.map((port, i) => (
                  <tr key={i} className="border-b hover:bg-muted/30 transition-colors">
                    <td className="px-4 py-2 font-mono">{port.port}/tcp</td>
                    <td className="px-4 py-2">
                      <span className={`inline-block px-2 py-0.5 rounded-full text-xs ${
                        port.state === "open" 
                          ? "bg-green-100 text-green-800"
                          : port.state === "filtered"
                          ? "bg-yellow-100 text-yellow-800" 
                          : "bg-red-100 text-red-800"
                      }`}>
                        {port.state}
                      </span>
                    </td>
                    <td className="px-4 py-2">{port.service}</td>
                    <td className="px-4 py-2 font-mono text-xs">{port.version || "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </TabsContent>

        <TabsContent value="topology">
          <NetworkTopology />
        </TabsContent>

        <TabsContent value="details" className="p-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 animate-fade-in">
            <div>
              <h3 className="text-lg font-medium mb-3">Host Information</h3>
              <div className="space-y-2">
                <div className="flex justify-between p-2 rounded bg-muted/40">
                  <span className="text-muted-foreground">IP Address:</span>
                  <span className="font-mono">{mockScanResult.host}</span>
                </div>
                <div className="flex justify-between p-2 rounded bg-muted/40">
                  <span className="text-muted-foreground">Status:</span>
                  <span className="font-medium text-security-green">{mockScanResult.status}</span>
                </div>
                <div className="flex justify-between p-2 rounded bg-muted/40">
                  <span className="text-muted-foreground">Operating System:</span>
                  <span>{mockScanResult.osDetails}</span>
                </div>
                <div className="flex justify-between p-2 rounded bg-muted/40">
                  <span className="text-muted-foreground">Latency:</span>
                  <span>{mockScanResult.latency}</span>
                </div>
              </div>
            </div>
            
            <div>
              <h3 className="text-lg font-medium mb-3">Service Summary</h3>
              <div className="space-y-2">
                <div className="p-2 rounded bg-green-50 text-green-700 flex justify-between">
                  <span>Open Ports:</span>
                  <span className="font-medium">3</span>
                </div>
                <div className="p-2 rounded bg-yellow-50 text-yellow-700 flex justify-between">
                  <span>Filtered Ports:</span>
                  <span className="font-medium">1</span>
                </div>
                <div className="p-2 rounded bg-red-50 text-red-700 flex justify-between">
                  <span>Closed Ports:</span>
                  <span className="font-medium">997</span>
                </div>
                <div className="p-2 rounded bg-blue-50 text-blue-700 flex justify-between">
                  <span>Total Services Identified:</span>
                  <span className="font-medium">4</span>
                </div>
              </div>
            </div>
            
            <div className="md:col-span-2">
              <h3 className="text-lg font-medium mb-3">Traceroute</h3>
              <table className="w-full border-collapse">
                <thead>
                  <tr className="border-b bg-muted/50">
                    <th className="px-4 py-2 text-left">Hop</th>
                    <th className="px-4 py-2 text-left">IP Address</th>
                    <th className="px-4 py-2 text-left">Hostname</th>
                    <th className="px-4 py-2 text-left">Time</th>
                  </tr>
                </thead>
                <tbody>
                  {mockScanResult.traceroute.map((hop, i) => (
                    <tr key={i} className="border-b hover:bg-muted/30 transition-colors">
                      <td className="px-4 py-2">{hop.hop}</td>
                      <td className="px-4 py-2 font-mono">{hop.ip}</td>
                      <td className="px-4 py-2">{hop.hostname || '-'}</td>
                      <td className="px-4 py-2">{hop.time}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="scans" className="p-4">
          <div className="space-y-4 animate-fade-in">
            <div className="border rounded-md p-4 hover:border-security-blue transition-colors">
              <div className="flex justify-between">
                <div>
                  <h4 className="font-medium">Scan #1032</h4>
                  <p className="text-muted-foreground text-sm">Ping scan on {target}</p>
                </div>
                <div className="text-right">
                  <p className="text-sm text-muted-foreground">April 9, 2025 - 18:31</p>
                  <p className="text-xs">Duration: 17.15s</p>
                </div>
              </div>
            </div>
            
            <div className="border rounded-md p-4 hover:border-security-blue transition-colors">
              <div className="flex justify-between">
                <div>
                  <h4 className="font-medium">Scan #1031</h4>
                  <p className="text-muted-foreground text-sm">Quick scan on 10.0.0.1</p>
                </div>
                <div className="text-right">
                  <p className="text-sm text-muted-foreground">April 9, 2025 - 18:15</p>
                  <p className="text-xs">Duration: 12.72s</p>
                </div>
              </div>
            </div>
            
            <div className="border rounded-md p-4 hover:border-security-blue transition-colors">
              <div className="flex justify-between">
                <div>
                  <h4 className="font-medium">Scan #1030</h4>
                  <p className="text-muted-foreground text-sm">Intense scan on 192.168.1.1</p>
                </div>
                <div className="text-right">
                  <p className="text-sm text-muted-foreground">April 9, 2025 - 17:45</p>
                  <p className="text-xs">Duration: 56.33s</p>
                </div>
              </div>
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </Card>
  );
}
