import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import LoginForm from "@/components/auth/LoginForm";
import SignupForm from "@/components/auth/SignupForm";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

export default function Auth() {
  const [tab, setTab] = useState("login");
  const [created, setCreated] = useState(false);
  return (
    <main className="min-h-screen grid place-items-center bg-zinc-950 px-5 py-12">
      <div className="w-full max-w-sm">
        <div className="flex gap-2 items-center font-semibold tracking-widest">
          <ShieldCheck className="text-teal-400" /> SIEM
        </div>
        <h1 className="text-3xl font-semibold tracking-tight mt-8 mb-2">
          Security operations
        </h1>
        <p className="text-sm text-zinc-400 mb-7">
          Access your workspace to review endpoint activity.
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
    </main>
  );
}
