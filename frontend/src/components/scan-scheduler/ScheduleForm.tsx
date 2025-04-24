
import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { 
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage
} from "@/components/ui/form";
import { 
  Select, 
  SelectContent, 
  SelectItem, 
  SelectTrigger, 
  SelectValue 
} from "@/components/ui/select";
import { useToast } from "@/hooks/use-toast";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { 
  Calendar, 
  CalendarClock, 
  RefreshCw, 
  Clock, 
  Fingerprint, 
  Network,
  Wifi, 
  Zap, 
  ShieldAlert, 
  Globe,
  AlertTriangle, 
  Scan, 
  ServerCrash, 
  Router, 
  Target, 
  Radar
} from "lucide-react";

// Scan profiles with descriptions
const scanProfiles = [
  {
    id: "ping",
    name: "Ping scan",
    description: "Simple ping scan to check if host is alive",
    command: "nmap -sP",
    icon: Wifi
  },
  {
    id: "quick",
    name: "Quick scan",
    description: "Fast scan of common ports",
    command: "nmap -T4 -F",
    icon: Zap
  },
  {
    id: "intense",
    name: "Intense scan",
    description: "Comprehensive scan of all TCP ports",
    command: "nmap -T4 -A -v",
    icon: ShieldAlert
  },
  {
    id: "udp",
    name: "Intense scan plus UDP",
    description: "Scans TCP and UDP ports",
    command: "nmap -sS -sU -T4 -A -v",
    icon: Globe
  },
  {
    id: "all-tcp",
    name: "Intense scan, all TCP ports",
    description: "Scans all 65535 TCP ports",
    command: "nmap -p 1-65535 -T4 -A -v",
    icon: AlertTriangle
  },
  {
    id: "no-ping",
    name: "Intense scan, no ping",
    description: "Doesn't ping before scanning",
    command: "nmap -T4 -A -v -Pn",
    icon: Scan
  },
  {
    id: "quick-plus",
    name: "Quick scan plus",
    description: "Quick scan with more port coverage",
    command: "nmap -sV -T4 -O -F --version-light",
    icon: ServerCrash
  },
  {
    id: "quick-tracert",
    name: "Quick traceroute",
    description: "Quick scan with traceroute",
    command: "nmap -sn --traceroute",
    icon: Router
  },
  {
    id: "regular",
    name: "Regular scan",
    description: "Standard scan with version detection",
    command: "nmap -sV",
    icon: Target
  },
  {
    id: "comprehensive",
    name: "Slow comprehensive scan",
    description: "In-depth scan with comprehensive tests",
    command: "nmap -sS -sU -T4 -A -v -PE -PP -PS80,443 -PA3389 -PU40125 -PY -g 53",
    icon: Radar
  },
];

const scheduleTypes = [
  { id: "once", name: "Once", description: "Run the scan one time" },
  { id: "daily", name: "Daily", description: "Run the scan every day" },
  { id: "weekly", name: "Weekly", description: "Run the scan once a week" },
  { id: "monthly", name: "Monthly", description: "Run the scan once a month" },
  { id: "custom", name: "Custom (Cron)", description: "Use cron expression for advanced scheduling" }
];

const days = [
  { value: "0", label: "Sunday" },
  { value: "1", label: "Monday" },
  { value: "2", label: "Tuesday" },
  { value: "3", label: "Wednesday" },
  { value: "4", label: "Thursday" },
  { value: "5", label: "Friday" },
  { value: "6", label: "Saturday" }
];

const scheduleFormSchema = z.object({
  name: z.string().min(3, { message: "Name must be at least 3 characters" }),
  target: z.string().min(1, { message: "Target is required" }),
  profile: z.string().min(1, { message: "Profile is required" }),
  scheduleType: z.string(),
  time: z.string().optional(),
  day: z.string().optional(),
  date: z.string().optional(),
  cronExpression: z.string().optional(),
});

type ScheduleFormValues = z.infer<typeof scheduleFormSchema>;

interface ScheduleFormProps {
  onScheduleCreated: () => void;
}

export default function ScheduleForm({ onScheduleCreated }: ScheduleFormProps) {
  const [advancedMode, setAdvancedMode] = useState(false);
  const { toast } = useToast();
  
  const form = useForm<ScheduleFormValues>({
    resolver: zodResolver(scheduleFormSchema),
    defaultValues: {
      name: "",
      target: "",
      profile: "ping",
      scheduleType: "daily",
      time: "12:00",
      day: "1",
      date: "1",
    },
  });

  const scheduleType = form.watch("scheduleType");
  const profile = form.watch("profile");
  
  const onSubmit = (values: ScheduleFormValues) => {
    console.log("Schedule form values:", values);
    
    // In a real app, this would save to the backend via API
    // For now, we'll just simulate success
    setTimeout(() => {
      // Add to local storage for demonstration
      const schedules = JSON.parse(localStorage.getItem("scheduledScans") || "[]");
      const newSchedule = {
        id: Date.now().toString(),
        ...values,
        nextRun: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
        status: "active",
        created: new Date().toISOString(),
      };
      
      schedules.push(newSchedule);
      localStorage.setItem("scheduledScans", JSON.stringify(schedules));
      
      onScheduleCreated();
    }, 500);
  };

  const selectedProfileIcon = scanProfiles.find(p => p.id === profile)?.icon || Fingerprint;
  const ProfileIcon = selectedProfileIcon;

  return (
    <div className="rounded-md border border-white/10 p-4 animate-fade-in bg-security-dark/50">
      <Form {...form}>
        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <FormField
              control={form.control}
              name="name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Schedule Name</FormLabel>
                  <FormControl>
                    <Input 
                      placeholder="Weekly server scan" 
                      {...field} 
                      className="bg-gray-800 border-white/10"
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            
            <FormField
              control={form.control}
              name="target"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Target</FormLabel>
                  <FormControl>
                    <Input 
                      placeholder="192.168.1.1 or example.com" 
                      {...field} 
                      className="bg-gray-800 border-white/10"
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
          </div>
          
          <FormField
            control={form.control}
            name="profile"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Scan Profile</FormLabel>
                <Select onValueChange={field.onChange} defaultValue={field.value}>
                  <FormControl>
                    <SelectTrigger className="bg-gray-800 border-white/10">
                      <div className="flex items-center gap-2">
                        <ProfileIcon className="h-4 w-4 text-security-blue" />
                        <SelectValue placeholder="Select a scan profile" />
                      </div>
                    </SelectTrigger>
                  </FormControl>
                  <SelectContent className="bg-gray-800 border-white/10">
                    {scanProfiles.map((profile) => {
                      const Icon = profile.icon;
                      return (
                        <SelectItem key={profile.id} value={profile.id}>
                          <div className="flex items-center gap-2">
                            <Icon className="h-4 w-4 text-security-blue" />
                            <span>{profile.name}</span>
                          </div>
                        </SelectItem>
                      );
                    })}
                  </SelectContent>
                </Select>
                <FormDescription className="text-muted-foreground text-xs">
                  {scanProfiles.find(p => p.id === profile)?.description}
                </FormDescription>
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="scheduleType"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Schedule Type</FormLabel>
                <Select onValueChange={field.onChange} defaultValue={field.value}>
                  <FormControl>
                    <SelectTrigger className="bg-gray-800 border-white/10">
                      <SelectValue placeholder="Select schedule type" />
                    </SelectTrigger>
                  </FormControl>
                  <SelectContent className="bg-gray-800 border-white/10">
                    {scheduleTypes.map((type) => (
                      <SelectItem key={type.id} value={type.id}>
                        {type.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <FormDescription className="text-muted-foreground text-xs">
                  {scheduleTypes.find(t => t.id === scheduleType)?.description}
                </FormDescription>
              </FormItem>
            )}
          />

          {scheduleType === "custom" ? (
            <FormField
              control={form.control}
              name="cronExpression"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Cron Expression</FormLabel>
                  <FormControl>
                    <Input 
                      placeholder="*/5 * * * *" 
                      {...field} 
                      className="bg-gray-800 border-white/10 font-mono"
                    />
                  </FormControl>
                  <FormDescription className="text-muted-foreground text-xs">
                    Use cron syntax for advanced scheduling: minute hour day-of-month month day-of-week
                  </FormDescription>
                  <FormMessage />
                </FormItem>
              )}
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {scheduleType !== "once" && scheduleType === "weekly" && (
                <FormField
                  control={form.control}
                  name="day"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Day of Week</FormLabel>
                      <Select onValueChange={field.onChange} defaultValue={field.value}>
                        <FormControl>
                          <SelectTrigger className="bg-gray-800 border-white/10">
                            <SelectValue placeholder="Select day" />
                          </SelectTrigger>
                        </FormControl>
                        <SelectContent className="bg-gray-800 border-white/10">
                          {days.map((day) => (
                            <SelectItem key={day.value} value={day.value}>{day.label}</SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </FormItem>
                  )}
                />
              )}
              
              {scheduleType !== "once" && scheduleType === "monthly" && (
                <FormField
                  control={form.control}
                  name="date"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Day of Month</FormLabel>
                      <Select onValueChange={field.onChange} defaultValue={field.value}>
                        <FormControl>
                          <SelectTrigger className="bg-gray-800 border-white/10">
                            <SelectValue placeholder="Select date" />
                          </SelectTrigger>
                        </FormControl>
                        <SelectContent className="bg-gray-800 border-white/10 max-h-[200px]">
                          {Array.from({ length: 31 }, (_, i) => (
                            <SelectItem key={i + 1} value={(i + 1).toString()}>
                              {i + 1}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </FormItem>
                  )}
                />
              )}
              
              <FormField
                control={form.control}
                name="time"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Time</FormLabel>
                    <FormControl>
                      <Input 
                        type="time" 
                        {...field} 
                        className="bg-gray-800 border-white/10"
                      />
                    </FormControl>
                  </FormItem>
                )}
              />
            </div>
          )}

          <div className="border-t border-white/10 pt-4 mt-4">
            <Button 
              type="submit"
              className="bg-security-blue hover:bg-security-blue/90 text-white transition-colors animate-hover-rise"
            >
              <CalendarClock className="mr-2 h-4 w-4" />
              Schedule Scan
            </Button>
          </div>
        </form>
      </Form>
    </div>
  );
}
