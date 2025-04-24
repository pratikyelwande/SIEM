
import React from "react";

export const AnimatedBackground: React.FC = () => {
  return (
    <div className="absolute inset-0 overflow-hidden">
      {/* Security-themed background with animated elements */}
      <div className="absolute inset-0 bg-[#0a0d14]"></div>
      
      {/* Animated grid lines */}
      <div className="absolute inset-0 opacity-10">
        <div className="absolute top-0 left-0 w-full h-full bg-grid-white/10 bg-[size:50px_50px] animate-grid-fade"></div>
      </div>
      
      {/* Animated glowing particles */}
      <div className="absolute inset-0">
        {Array.from({ length: 20 }).map((_, i) => (
          <div 
            key={i}
            className="absolute rounded-full bg-security-blue animate-pulse-glow"
            style={{
              width: `${Math.random() * 4 + 1}px`,
              height: `${Math.random() * 4 + 1}px`,
              top: `${Math.random() * 100}%`,
              left: `${Math.random() * 100}%`,
              opacity: Math.random() * 0.5 + 0.2,
              animationDelay: `${Math.random() * 5}s`,
              animationDuration: `${Math.random() * 10 + 10}s`
            }}
          />
        ))}
      </div>
      
      {/* Network pulse animation */}
      <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2">
        <div className="w-[200px] h-[200px] rounded-full border border-security-blue/20 opacity-0 animate-network-pulse"></div>
        <div className="w-[200px] h-[200px] rounded-full border border-security-blue/20 opacity-0 animate-network-pulse" style={{ animationDelay: '0.5s' }}></div>
        <div className="w-[200px] h-[200px] rounded-full border border-security-blue/20 opacity-0 animate-network-pulse" style={{ animationDelay: '1s' }}></div>
      </div>
      
      {/* Glowing gradient overlay */}
      <div className="absolute inset-0 bg-gradient-to-tr from-security-blue/10 to-transparent opacity-30"></div>
    </div>
  );
};
