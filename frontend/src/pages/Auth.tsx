
import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { AnimatedBackground } from "@/components/auth/AnimatedBackground";
import LoginForm from "@/components/auth/LoginForm";
import SignupForm from "@/components/auth/SignupForm";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/use-toast";

const Auth = () => {
  const [tab, setTab] = useState<"login" | "signup">("login");
  const navigate = useNavigate();
  const { toast } = useToast();

  const handleLoginSuccess = () => {
    toast({
      title: "Login successful",
      description: "Welcome back!",
    });
    navigate("/dashboard");
  };

  const handleSignupSuccess = () => {
    toast({
      title: "Account created",
      description: "Please check your email to verify your account",
    });
    setTab("login");
  };

  return (
    <div className="relative min-h-screen w-full flex items-center justify-center overflow-hidden bg-black">
      <AnimatedBackground />

      <div className="relative z-10 w-full max-w-md px-4">
        <Card className="border-white/10 bg-black/50 backdrop-blur-xl shadow-lg">
          <CardHeader className="space-y-1">
            <CardTitle className="text-2xl font-bold text-center text-gradient">
              {tab === "login" ? "Welcome Back" : "Create an Account"}
            </CardTitle>
            <CardDescription className="text-center text-white/70">
              {tab === "login"
                ? "Sign in to access your secure dashboard"
                : "Fill in your details to get started"}
            </CardDescription>
          </CardHeader>

          <Tabs value={tab} onValueChange={(value) => setTab(value as "login" | "signup")} className="w-full">
            <TabsList className="grid grid-cols-2 mx-6">
              <TabsTrigger value="login">Login</TabsTrigger>
              <TabsTrigger value="signup">Sign up</TabsTrigger>
            </TabsList>

            <CardContent className="pt-6">
              <TabsContent value="login" className="mt-0">
                <LoginForm onSuccess={handleLoginSuccess} />
              </TabsContent>

              <TabsContent value="signup" className="mt-0">
                <SignupForm onSuccess={handleSignupSuccess} />
              </TabsContent>
            </CardContent>
          </Tabs>

          <CardFooter className="flex flex-col space-y-4 border-t border-white/10 pt-4">
            <div className="relative">
              <div className="absolute inset-0 flex items-center">
                <span className="w-full border-t border-white/10" />
              </div>
              <div className="relative flex justify-center text-xs">
                <span className="bg-card px-2 text-muted-foreground">
                  Or continue with
                </span>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <a href={`${import.meta.env.VITE_BACKEND_URL}/auth/google`}>
                <button className="flex items-center justify-center gap-2 h-10 rounded-md border border-input bg-background px-4 py-2 text-sm hover:bg-accent hover:text-accent-foreground transition-colors">
                  <svg className="h-5 w-6" viewBox="0 0 24 24">
                    <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4" />
                    <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853" />
                    <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05" />
                    <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335" />
                  </svg>
                  Google
                </button>
              </a>
              <a href={`${import.meta.env.VITE_BACKEND_URL}/auth/google`}>
                <button className="flex items-center justify-center gap-2 h-10 rounded-md border border-input bg-background px-4 py-2 text-sm hover:bg-accent hover:text-accent-foreground transition-colors">
                  <svg className="h-5 w-6" fill="currentColor" viewBox="0 0 24 24">
                    <path d="M12 2C6.48 2 2 6.48 2 12c0 4.99 3.67 9.16 8.64 9.94.63.11.86-.27.86-.58v-2.21c-3.53.77-4.28-1.7-4.28-1.7-.58-1.47-1.42-1.87-1.42-1.87-1.16-.79.09-.77.09-.77 1.28.09 1.95 1.34 1.95 1.34 1.14 1.95 2.99 1.38 3.72 1.05.11-.83.45-1.38.81-1.7-2.85-.32-5.83-1.42-5.83-6.31 0-1.4.5-2.56 1.32-3.46-.13-.32-.57-.91-.03-1.85 0 0 1.08-.35 3.55 1.32.72-.2 1.47-.29 2.22-.29s1.5.09 2.22.29c2.47-1.67 3.55-1.32 3.55-1.32.54.94.1 1.53-.03 1.85.82.9 1.32 2.06 1.32 3.46 0 4.91-2.98 5.99-5.84 6.31.46.4.86 1.17.86 2.34v3.47c0 .31.24.7.87.58 4.98-.78 8.64-4.95 8.64-9.94 0-5.52-4.48-10-10-10z" />
                  </svg>
                  GitHub
                </button>
              </a>
            </div>
          </CardFooter>
        </Card>
      </div>
    </div>
  );
};

export default Auth;
