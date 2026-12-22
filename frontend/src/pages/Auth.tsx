import { useState, useEffect } from "react";
import Signal from "@/components/auth/Signal";
import LoginForm from "@/components/auth/LoginForm";
import SignupForm from "@/components/auth/SignupForm";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

export default function Auth() {
  const [tab, setTab] = useState("login");
  const [created, setCreated] = useState(false);
  useEffect(() => {
    document.title = "Workspace access · SIEM";
  }, []);
  return (
    <main className="auth-page">
      <section className="auth-art">
        <div className="brand">
          <img src="/siem.svg" width="30" alt="" /> SIEM
        </div>
        <Signal />
        <div className="auth-caption">
          <h1>Security operations</h1>
          <p>Monitor endpoints, triage alerts and investigate incidents.</p>
        </div>
      </section>
      <div className="auth-side">
        <div className="auth-form page-entry">
          <h2>Workspace access</h2>
          <p className="text-sm text-zinc-400 mt-2 mb-7">
            {tab === "login"
              ? "Sign in with your SIEM account."
              : "Create an account to request workspace access."}
          </p>
          <Tabs value={tab} onValueChange={setTab}>
            <TabsList className="grid grid-cols-2 mb-6">
              <TabsTrigger value="login">Sign in</TabsTrigger>
              <TabsTrigger value="signup">Create account</TabsTrigger>
            </TabsList>
            <TabsContent value="login">
              {created && (
                <p role="status" className="mb-4 text-teal-300">
                  Account created. Sign in to continue.
                </p>
              )}
              <LoginForm onSuccess={() => setCreated(false)} />
            </TabsContent>
            <TabsContent value="signup">
              <SignupForm
                onSuccess={() => {
                  setCreated(true);
                  setTab("login");
                }}
              />
            </TabsContent>
          </Tabs>
        </div>
      </div>
    </main>
  );
}
