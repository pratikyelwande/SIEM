
import React from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Shield, CheckCircle, BarChart3, Network, ChevronRight, Lock, ServerCrash, AlertTriangle } from "lucide-react";
import { motion } from "framer-motion";

const FeatureCard = ({ 
  icon: Icon, 
  title, 
  description, 
  delay 
}: { 
  icon: React.ElementType; 
  title: string; 
  description: string; 
  delay: number;
}) => (
  <motion.div 
    className="security-card p-6 rounded-lg text-center hover:border-security-blue transition-colors"
    initial={{ opacity: 0, y: 20 }}
    whileInView={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.5, delay }}
    viewport={{ once: true }}
  >
    <div className="flex justify-center mb-4">
      <div className="w-14 h-14 rounded-full bg-[#121a2e] flex items-center justify-center">
        <Icon className="w-7 h-7 text-security-blue animate-glow-pulse" />
      </div>
    </div>
    <h2 className="text-xl font-semibold mb-2">{title}</h2>
    <p className="text-muted-foreground mt-2">
      {description}
    </p>
  </motion.div>
);

const AnimatedText = ({ children }: { children: React.ReactNode }) => (
  <motion.span
    initial={{ opacity: 0 }}
    animate={{ opacity: 1 }}
    transition={{ duration: 1 }}
  >
    {children}
  </motion.span>
);

const AnimatedBackground = () => (
  <div className="absolute inset-0 -z-10 overflow-hidden">
    {/* Security-themed background with animated elements */}
    <div className="absolute inset-0 bg-[#070b13]"></div>
    
    {/* Animated grid lines */}
    <div className="absolute inset-0 opacity-5">
      <div className="h-full w-full bg-[url('data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNjAiIGhlaWdodD0iNjAiIHZpZXdCb3g9IjAgMCA2MCA2MCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48ZyBmaWxsPSJub25lIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiPjxnIGZpbGw9IiNmZmYiIGZpbGwtb3BhY2l0eT0iLjQiPjxwYXRoIGQ9Ik0yOS41IDQ3LjVoMXYxM2gtMXpNMzAgMGgxdjEzaC0xek0wIDMwaDEzdjFIMHpNNDcgMzBoMTN2MUg0N3oiLz48L2c+PC9nPjwvc3ZnPg==')]"></div>
    </div>
    
    {/* Animated glowing particles */}
    <div className="absolute inset-0">
      {Array.from({ length: 30 }).map((_, i) => (
        <motion.div 
          key={i}
          className="absolute rounded-full bg-security-blue/30"
          style={{
            width: `${Math.random() * 4 + 1}px`,
            height: `${Math.random() * 4 + 1}px`,
            filter: 'blur(1px)'
          }}
          animate={{
            x: [Math.random() * 100, Math.random() * window.innerWidth],
            y: [Math.random() * 100, Math.random() * window.innerHeight],
          }}
          transition={{
            duration: Math.random() * 30 + 20,
            repeat: Infinity,
            repeatType: "reverse",
            ease: "linear"
          }}
        />
      ))}
    </div>
    
    {/* Network visualization in the background */}
    <div className="absolute bottom-0 left-0 right-0 h-64 opacity-20 bg-gradient-to-t from-security-blue/10 to-transparent"></div>
  </div>
);

const Landing = () => {
  return (
    <div className="flex flex-col min-h-screen bg-[#070b13] text-white relative overflow-hidden">
      <AnimatedBackground />
      
      {/* Header */}
      <header className="z-10 w-full py-6 px-8">
        <div className="max-w-7xl mx-auto flex justify-between items-center">
          <div className="flex items-center gap-3">
            <Shield className="h-8 w-8 text-security-blue animate-glow-pulse" />
            <span className="text-2xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-white to-white/80">SEIM</span>
          </div>
          <div className="flex gap-4 items-center">
            <Link to="/auth" className="text-sm text-muted-foreground hover:text-white transition-colors">
              Sign In
            </Link>
            <Button asChild className="rounded-full px-6 bg-security-blue hover:bg-blue-600 animate-fade-in">
              <Link to="/auth">
                Get Started
              </Link>
            </Button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <motion.section 
        className="z-10 text-center py-24 px-6"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 1 }}
      >
        <div className="max-w-4xl mx-auto">
          <motion.div 
            className="inline-block bg-security-blue/10 backdrop-blur-sm border border-security-blue/20 rounded-full px-4 py-1 mb-4"
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
          >
            <span className="text-sm font-medium text-security-blue">Security Information and Event Management</span>
          </motion.div>
          
          <motion.h1 
            className="text-4xl md:text-6xl font-bold mb-6 leading-tight"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.4 }}
          >
            <AnimatedText>
              Comprehensive Security Intelligence
            </AnimatedText>
          </motion.h1>
          
          <motion.p 
            className="text-lg md:text-xl text-muted-foreground mb-8 max-w-2xl mx-auto"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.6 }}
          >
            Monitor, detect, and respond to security threats across your network with advanced 
            vulnerability assessment and real-time analysis.
          </motion.p>
          
          <motion.div 
            className="flex flex-col md:flex-row gap-4 justify-center"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.8 }}
          >
            <Button asChild size="lg" className="rounded-full bg-gradient-to-r from-security-blue to-blue-600 hover:opacity-90 transition-opacity animate-pulse-glow">
              <Link to="/auth">
                Get Started <ChevronRight className="ml-1 h-4 w-4" />
              </Link>
            </Button>
            <Button asChild variant="outline" size="lg" className="rounded-full animate-fade-in">
              <Link to="/portscanner">
                Try Port Scanner <Network className="ml-1 h-4 w-4" />
              </Link>
            </Button>
          </motion.div>
        </div>
      </motion.section>

      {/* Features Section */}
      <section className="z-10 py-24 px-6 bg-[#080c15]/80 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto">
          <motion.div 
            className="text-center mb-16"
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            viewport={{ once: true }}
          >
            <h2 className="text-3xl md:text-4xl font-bold mb-4">Advanced Security Features</h2>
            <p className="text-muted-foreground max-w-2xl mx-auto">
              Our platform provides comprehensive security tools designed for modern threat landscapes.
            </p>
          </motion.div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
            <FeatureCard 
              icon={AlertTriangle} 
              title="Vulnerability Detection" 
              description="Identify security risks with advanced scanning techniques and proactive monitoring."
              delay={0.1}
            />
            <FeatureCard 
              icon={CheckCircle} 
              title="Automated Compliance" 
              description="Meet industry standards with automated compliance checks and reporting."
              delay={0.2}
            />
            <FeatureCard 
              icon={BarChart3} 
              title="Real-time Reporting" 
              description="Get insights into your security posture with comprehensive dashboards."
              delay={0.3}
            />
            <FeatureCard 
              icon={Network} 
              title="Port Scanning" 
              description="Detect open ports and services that might be exploited if vulnerabilities exist."
              delay={0.4}
            />
          </div>
        </div>
      </section>

      {/* About Section */}
      <motion.section 
        className="z-10 py-24 px-6"
        initial={{ opacity: 0 }}
        whileInView={{ opacity: 1 }}
        transition={{ duration: 0.8 }}
        viewport={{ once: true }}
      >
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-3xl font-bold mb-6">About Our Platform</h2>
          <p className="text-muted-foreground mb-8">
            SEIM provides cutting-edge vulnerability assessment tools to protect organizations from cyber threats. 
            Built for security professionals, our platform offers comprehensive security monitoring, detection, 
            and response capabilities to safeguard your digital assets.
          </p>
          
          <div className="flex flex-col md:flex-row gap-8 mt-12">
            <motion.div 
              className="flex-1 security-card p-6 backdrop-blur-sm"
              whileHover={{ y: -5 }}
              transition={{ type: "spring", stiffness: 300 }}
            >
              <Lock className="h-10 w-10 text-security-blue mb-4 mx-auto" />
              <h3 className="text-xl font-semibold mb-2">Enterprise Security</h3>
              <p className="text-muted-foreground">
                Comprehensive protection for large-scale networks and infrastructure with advanced threat detection.
              </p>
            </motion.div>
            
            <motion.div 
              className="flex-1 security-card p-6 backdrop-blur-sm"
              whileHover={{ y: -5 }}
              transition={{ type: "spring", stiffness: 300 }}
            >
              <ServerCrash className="h-10 w-10 text-security-blue mb-4 mx-auto" />
              <h3 className="text-xl font-semibold mb-2">Incident Response</h3>
              <p className="text-muted-foreground">
                Rapid detection and response to security incidents with automated workflows and alerts.
              </p>
            </motion.div>
          </div>
        </div>
      </motion.section>

      {/* CTA Section */}
      <motion.section 
        className="z-10 py-24 px-6 bg-gradient-to-b from-[#0a101e] to-[#0d1425]"
        initial={{ opacity: 0 }}
        whileInView={{ opacity: 1 }}
        transition={{ duration: 0.8 }}
        viewport={{ once: true }}
      >
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-3xl font-bold mb-4">Ready to Secure Your Network?</h2>
          <p className="text-muted-foreground mb-8">
            Start protecting your organization with our advanced security platform today.
          </p>
          <Button asChild size="lg" className="rounded-full bg-gradient-to-r from-security-blue to-blue-600 hover:opacity-90 transition-opacity">
            <Link to="/auth">
              Get Started Now <ChevronRight className="ml-1 h-4 w-4" />
            </Link>
          </Button>
        </div>
      </motion.section>

      {/* Footer */}
      <footer className="z-10 w-full py-8 bg-[#0a0d14] text-center border-t border-white/5">
        <div className="max-w-7xl mx-auto px-6">
          <div className="flex justify-center items-center gap-2 mb-4">
            <Shield className="h-5 w-5 text-security-blue" />
            <span className="text-lg font-semibold">SEIM</span>
          </div>
          <p className="text-muted-foreground">© 2025 Security Information & Event Management. All Rights Reserved.</p>
        </div>
      </footer>
    </div>
  );
};

export default Landing;
