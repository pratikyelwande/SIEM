
import React from 'react';
import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, ResponsiveContainer, Tooltip } from 'recharts';
import { Info, AlertTriangle, AlertOctagon } from 'lucide-react';
import { format } from 'date-fns';

interface LogData {
  id: string;
  timestamp: Date;
  source: string;
  sourceIp: string;
  severity: string;
  message: string;
  details: object;
}

interface LogChartProps {
  logs: LogData[];
}

export const LogChart = ({ logs }: LogChartProps) => {
  // Process logs for the chart
  const processLogsForChart = () => {
    // Sort logs by timestamp
    const sortedLogs = [...logs].sort((a, b) => a.timestamp.getTime() - b.timestamp.getTime());
    
    // Group logs by hour
    const groupedByHour = sortedLogs.reduce((acc: Record<string, { time: string, info: number, warning: number, error: number, timestamp: Date }>, log) => {
      const hourKey = format(log.timestamp, 'yyyy-MM-dd HH:00');
      
      if (!acc[hourKey]) {
        acc[hourKey] = {
          time: format(log.timestamp, 'HH:mm'),
          info: 0,
          warning: 0,
          error: 0,
          timestamp: log.timestamp
        };
      }
      
      // Increment the count for the severity
      acc[hourKey][log.severity as 'info' | 'warning' | 'error']++;
      
      return acc;
    }, {});
    
    // Convert to array for the chart
    return Object.values(groupedByHour);
  };

  const chartData = processLogsForChart();

  const config = {
    info: {
      label: "Info",
      icon: Info,
      color: "#3b82f6" // blue-500
    },
    warning: {
      label: "Warning",
      icon: AlertTriangle,
      color: "#eab308" // yellow-500
    },
    error: {
      label: "Error",
      icon: AlertOctagon,
      color: "#ef4444" // red-500
    },
  };

  return (
    <ChartContainer 
      config={config}
      className="h-full w-full p-2"
    >
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={chartData}
          margin={{ top: 10, right: 30, left: 0, bottom: 0 }}
        >
          <defs>
            <linearGradient id="colorInfo" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.8}/>
              <stop offset="95%" stopColor="#3b82f6" stopOpacity={0}/>
            </linearGradient>
            <linearGradient id="colorWarning" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#eab308" stopOpacity={0.8}/>
              <stop offset="95%" stopColor="#eab308" stopOpacity={0}/>
            </linearGradient>
            <linearGradient id="colorError" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#ef4444" stopOpacity={0.8}/>
              <stop offset="95%" stopColor="#ef4444" stopOpacity={0}/>
            </linearGradient>
          </defs>
          <XAxis 
            dataKey="time" 
            stroke="#888888"
            fontSize={12}
            tickLine={false}
            axisLine={false}
          />
          <YAxis 
            stroke="#888888"
            fontSize={12}
            tickLine={false}
            axisLine={false}
            tickFormatter={(value) => `${value}`}
          />
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#333333" />
          <Tooltip
            content={({ active, payload }) => {
              if (active && payload && payload.length) {
                return (
                  <div className="rounded-lg border bg-background p-2 shadow-md">
                    <div className="grid grid-cols-2 gap-2">
                      <div className="text-xs font-medium">Timestamp:</div>
                      <div className="text-xs">{format(payload[0].payload.timestamp, 'MMM d, HH:mm')}</div>
                      
                      {payload.map((entry) => (
                        <React.Fragment key={String(entry.dataKey)}>
                          <div className="text-xs font-medium capitalize">{String(entry.dataKey)}:</div>
                          <div className="text-xs">{String(entry.value)} logs</div>
                        </React.Fragment>
                      ))}
                    </div>
                  </div>
                );
              }
              return null;
            }}
          />
          <Area 
            type="monotone" 
            dataKey="info" 
            stroke="#3b82f6" 
            fillOpacity={1} 
            fill="url(#colorInfo)" 
          />
          <Area 
            type="monotone" 
            dataKey="warning" 
            stroke="#eab308" 
            fillOpacity={1} 
            fill="url(#colorWarning)" 
          />
          <Area 
            type="monotone" 
            dataKey="error" 
            stroke="#ef4444" 
            fillOpacity={1} 
            fill="url(#colorError)" 
          />
        </AreaChart>
      </ResponsiveContainer>
    </ChartContainer>
  );
};
