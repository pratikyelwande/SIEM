
import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Drawer, DrawerContent, DrawerHeader, DrawerTitle, DrawerDescription, DrawerFooter } from "@/components/ui/drawer";
import { Popover, PopoverTrigger, PopoverContent } from "@/components/ui/popover";
import { Badge } from "@/components/ui/badge";
import { Pagination, PaginationContent, PaginationItem, PaginationLink, PaginationNext, PaginationPrevious } from "@/components/ui/pagination";
import { Table, TableHeader, TableRow, TableHead, TableBody, TableCell } from "@/components/ui/table";
import { Calendar as CalendarIcon, Search, Filter, List, BarChart, Clock, Info, AlertTriangle, AlertOctagon, ExternalLink } from "lucide-react";
import { format } from "date-fns";
import { LogChart } from "@/components/log-analyzer/LogChart";
import { cn } from "@/lib/utils";
import { LogSourcesPanel } from "@/components/log-analyzer/LogSourcesPanel";
import { LogDetailView } from "@/components/log-analyzer/LogDetailView";

// Mock data for logs
const LOGS = [
  {
    id: "1",
    timestamp: new Date("2025-04-12T10:30:00"),
    source: "Nmap",
    sourceIp: "192.168.1.105",
    severity: "info",
    message: "Port 80 open on 192.168.1.10",
    details: { scan_type: "TCP SYN", ports: [80, 443, 22], target: "192.168.1.10" }
  },
  {
    id: "2",
    timestamp: new Date("2025-04-12T10:32:00"),
    source: "System",
    sourceIp: "192.168.1.1",
    severity: "warning",
    message: "High CPU usage detected (85%)",
    details: { cpu: "85%", memory: "60%", process: "apache2" }
  },
  {
    id: "3",
    timestamp: new Date("2025-04-12T10:35:00"),
    source: "Firewall",
    sourceIp: "192.168.1.1",
    severity: "error",
    message: "Multiple failed login attempts",
    details: { user: "admin", attempts: 5, ip: "203.0.113.100", country: "Unknown" }
  },
  {
    id: "4",
    timestamp: new Date("2025-04-12T10:40:00"),
    source: "System",
    sourceIp: "192.168.1.2",
    severity: "info",
    message: "User login successful",
    details: { user: "john.doe", ip: "192.168.1.50", session_id: "sess_1a2b3c" }
  },
  {
    id: "5",
    timestamp: new Date("2025-04-12T10:45:00"),
    source: "Nmap",
    sourceIp: "192.168.1.105",
    severity: "warning",
    message: "New host discovered on network",
    details: { mac: "00:1A:2B:3C:4D:5E", ip: "192.168.1.200", hostname: "unknown-device" }
  },
  {
    id: "6",
    timestamp: new Date("2025-04-12T10:50:00"),
    source: "Firewall",
    sourceIp: "192.168.1.1",
    severity: "error",
    message: "Potential port scan detected",
    details: { source_ip: "203.0.113.101", ports: "multiple", packets: 150 }
  },
  {
    id: "7",
    timestamp: new Date("2025-04-12T10:55:00"),
    source: "System",
    sourceIp: "192.168.1.3",
    severity: "info",
    message: "Service restarted successfully",
    details: { service: "nginx", duration: "1.2s", trigger: "config change" }
  },
  {
    id: "8",
    timestamp: new Date("2025-04-12T11:00:00"),
    source: "Firewall",
    sourceIp: "192.168.1.1",
    severity: "warning",
    message: "Unusual outbound traffic detected",
    details: { destination: "198.51.100.1", port: 8080, protocol: "TCP", bytes: 15000 }
  }
];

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

const LogAnalyzer = () => {
  const [viewMode, setViewMode] = useState<'table' | 'timeline'>('table');
  const [dateRange, setDateRange] = useState<Date | undefined>(new Date());
  const [searchTerm, setSearchTerm] = useState("");
  const [sourceFilter, setSourceFilter] = useState<string>("all");
  const [severityFilter, setSeverityFilter] = useState<string>("all");
  const [selectedLog, setSelectedLog] = useState<(typeof LOGS)[number] | null>(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const [page, setPage] = useState(1);
  const logsPerPage = 5;

  // Filter logs based on search and filters
  const filteredLogs = LOGS.filter((log) => {
    const matchesSearch = searchTerm === "" || 
      log.message.toLowerCase().includes(searchTerm.toLowerCase()) ||
      log.sourceIp.includes(searchTerm);
    
    const matchesSource = sourceFilter === "all" || log.source === sourceFilter;
    const matchesSeverity = severityFilter === "all" || log.severity === severityFilter;
    
    return matchesSearch && matchesSource && matchesSeverity;
  });

  // Paginate logs
  const paginatedLogs = filteredLogs.slice(
    (page - 1) * logsPerPage,
    page * logsPerPage
  );

  // Open log details drawer
  const handleLogClick = (log: (typeof LOGS)[number]) => {
    setSelectedLog(log);
    setIsDrawerOpen(true);
  };

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-bold tracking-tight mb-2">Log Analyzer</h1>
        <p className="text-muted-foreground">
          View, filter, and search through logs collected from various sources.
        </p>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        {/* Left sidebar - Source Management */}
        <div className="md:col-span-1">
          <LogSourcesPanel />
        </div>

        {/* Main content area */}
        <div className="md:col-span-3 space-y-6">
          {/* Search and filters */}
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-lg flex items-center">
                <Filter className="mr-2 h-5 w-5" /> Filters & Search
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="flex flex-col sm:flex-row gap-4">
                  <div className="relative flex-1">
                    <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                    <Input
                      type="search"
                      placeholder="Search logs by message, IP..."
                      className="pl-8"
                      value={searchTerm}
                      onChange={(e) => setSearchTerm(e.target.value)}
                    />
                  </div>
                  
                  <div className="flex flex-row gap-2">
                    <Button
                      variant={viewMode === 'table' ? 'default' : 'outline'}
                      size="sm"
                      onClick={() => setViewMode('table')}
                    >
                      <List className="h-4 w-4 mr-1" /> Table
                    </Button>
                    <Button
                      variant={viewMode === 'timeline' ? 'default' : 'outline'}
                      size="sm"
                      onClick={() => setViewMode('timeline')}
                    >
                      <BarChart className="h-4 w-4 mr-1" /> Timeline
                    </Button>
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row gap-4">
                  <div className="flex-1">
                    <Popover>
                      <PopoverTrigger asChild>
                        <Button
                          variant="outline"
                          className="w-full justify-start text-left font-normal"
                        >
                          <CalendarIcon className="mr-2 h-4 w-4" />
                          {dateRange ? format(dateRange, "PPP") : "Pick a date"}
                        </Button>
                      </PopoverTrigger>
                      <PopoverContent className="w-auto p-0">
                        <Calendar
                          mode="single"
                          selected={dateRange}
                          onSelect={setDateRange}
                          initialFocus
                        />
                      </PopoverContent>
                    </Popover>
                  </div>

                  <div className="flex-1">
                    <Select value={sourceFilter} onValueChange={setSourceFilter}>
                      <SelectTrigger>
                        <SelectValue placeholder="Source" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All Sources</SelectItem>
                        <SelectItem value="Nmap">Nmap</SelectItem>
                        <SelectItem value="System">System</SelectItem>
                        <SelectItem value="Firewall">Firewall</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="flex-1">
                    <Select value={severityFilter} onValueChange={setSeverityFilter}>
                      <SelectTrigger>
                        <SelectValue placeholder="Severity" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All Severities</SelectItem>
                        <SelectItem value="info">Info</SelectItem>
                        <SelectItem value="warning">Warning</SelectItem>
                        <SelectItem value="error">Error</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Logs display */}
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-lg">
                Logs {filteredLogs.length > 0 && `(${filteredLogs.length})`}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <Tabs value={viewMode} onValueChange={(value) => setViewMode(value as 'table' | 'timeline')}>
                <TabsList className="hidden">
                  <TabsTrigger value="table">Table</TabsTrigger>
                  <TabsTrigger value="timeline">Timeline</TabsTrigger>
                </TabsList>

                <TabsContent value="table" className="mt-0">
                  {paginatedLogs.length > 0 ? (
                    <div>
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Time</TableHead>
                            <TableHead>Source</TableHead>
                            <TableHead>IP</TableHead>
                            <TableHead>Severity</TableHead>
                            <TableHead>Message</TableHead>
                            <TableHead></TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {paginatedLogs.map((log) => (
                            <TableRow 
                              key={log.id}
                              className="cursor-pointer hover:bg-[#0f1219]"
                              onClick={() => handleLogClick(log)}
                            >
                              <TableCell className="font-mono text-xs whitespace-nowrap">
                                <Clock className="h-3 w-3 inline mr-1 text-muted-foreground" />
                                {format(log.timestamp, "HH:mm:ss")}
                              </TableCell>
                              <TableCell>
                                <Badge variant="outline">{log.source}</Badge>
                              </TableCell>
                              <TableCell className="font-mono text-xs">
                                {log.sourceIp}
                              </TableCell>
                              <TableCell>
                                <div className={cn(
                                  "flex items-center gap-1", 
                                  {
                                    "text-blue-500": log.severity === "info",
                                    "text-yellow-500": log.severity === "warning",
                                    "text-red-500": log.severity === "error",
                                  }
                                )}>
                                  <SeverityIcon severity={log.severity} />
                                  <span className="capitalize text-xs">{log.severity}</span>
                                </div>
                              </TableCell>
                              <TableCell className="max-w-[300px] truncate">
                                {log.message}
                              </TableCell>
                              <TableCell>
                                <Button size="icon" variant="ghost">
                                  <ExternalLink className="h-4 w-4" />
                                </Button>
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>

                      <div className="mt-4">
                        <Pagination>
                          <PaginationContent>
                            <PaginationItem>
                              <PaginationPrevious 
                                onClick={() => setPage(p => Math.max(1, p - 1))} 
                                className={page === 1 ? "pointer-events-none opacity-50" : ""}
                              />
                            </PaginationItem>
                            {Array.from({ length: Math.ceil(filteredLogs.length / logsPerPage) }).map((_, i) => (
                              <PaginationItem key={i}>
                                <PaginationLink
                                  isActive={page === i + 1}
                                  onClick={() => setPage(i + 1)}
                                >
                                  {i + 1}
                                </PaginationLink>
                              </PaginationItem>
                            ))}
                            <PaginationItem>
                              <PaginationNext 
                                onClick={() => setPage(p => Math.min(Math.ceil(filteredLogs.length / logsPerPage), p + 1))} 
                                className={page >= Math.ceil(filteredLogs.length / logsPerPage) ? "pointer-events-none opacity-50" : ""}
                              />
                            </PaginationItem>
                          </PaginationContent>
                        </Pagination>
                      </div>
                    </div>
                  ) : (
                    <div className="py-6 text-center text-muted-foreground">
                      No logs matching your search criteria
                    </div>
                  )}
                </TabsContent>

                <TabsContent value="timeline" className="mt-0">
                  <div className="h-[400px]">
                    <LogChart logs={filteredLogs} />
                  </div>
                </TabsContent>
              </Tabs>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Log details drawer */}
      <Drawer open={isDrawerOpen} onOpenChange={setIsDrawerOpen}>
        <DrawerContent>
          <DrawerHeader>
            <DrawerTitle>Log Details</DrawerTitle>
            <DrawerDescription>
              {selectedLog && `${format(selectedLog.timestamp, "MMM d, yyyy HH:mm:ss")} - ${selectedLog.source}`}
            </DrawerDescription>
          </DrawerHeader>
          <div className="px-4 py-2">
            {selectedLog && <LogDetailView log={selectedLog} />}
          </div>
          <DrawerFooter>
            <Button variant="outline" onClick={() => setIsDrawerOpen(false)}>
              Close
            </Button>
          </DrawerFooter>
        </DrawerContent>
      </Drawer>
    </div>
  );
};

export default LogAnalyzer;
