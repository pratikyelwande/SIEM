
import React from 'react';
import { NetworkConfigPanel } from '@/components/network-config/NetworkConfigPanel';
import { NetworkHistoryPanel } from '@/components/network-config/NetworkHistoryPanel';

const NetworkConfiguration = () => {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight mb-2">Network Configuration & Evasion</h1>
        <p className="text-muted-foreground">
          Configure and manage network interfaces, IP addresses, and MAC addresses.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <NetworkConfigPanel />
        <NetworkHistoryPanel />
      </div>
    </div>
  );
};

export default NetworkConfiguration;
