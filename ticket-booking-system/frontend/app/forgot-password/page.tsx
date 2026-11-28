"use client";

import { useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { authService } from "@/services/api.service";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [devToken, setDevToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {

        
      const res = await authService.forgotPassword(email);
      toast.success(res.message);
      if (res.data?.reset_token_dev) setDevToken(res.data.reset_token_dev);
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };
   
  return (
    <div className="mx-auto max-w-md px-4 py-14">
      <Card>
        <CardHeader>
          <CardTitle>Forgot Password</CardTitle>
          <CardDescription>Enter your email to receive a password reset link.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={onSubmit} className="space-y-4">
            <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? "Sending..." : "Send Reset Link"}
            </Button>
          </form>
          {devToken && (
            <div className="rounded-lg bg-muted p-3 text-xs space-y-1">
              <p className="font-semibold">Dev Reset Token:</p>
              <Link href={`/reset-password?token=${devToken}`} className="text-primary underline break-all">
                Click here to reset password..
              </Link>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

// Ui changed




