"use client";

import { useState, useEffect } from "react";
import { toast } from "sonner";
import { RoleGuard } from "@/components/shared/role-guard";
import { useAuth } from "@/hooks/use-auth";
import { authService } from "@/services/api.service";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  useEffect(() => {
    if (user) {
      setFullName(user.full_name);
      setPhone(user.phone_number || "");
    }
  }, [user]);

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await authService.updateMe({ full_name: fullName, phone_number: phone });
      await refreshUser();
      toast.success("Profile updated!");
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const changePwd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await authService.changePassword({ current_password: currentPassword, new_password: newPassword });
      setCurrentPassword("");
      setNewPassword("");
      toast.success("Password updated!");
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  return (
    <RoleGuard>
      <div className="mx-auto max-w-2xl px-4 py-10 space-y-6">
        <h1 className="text-3xl font-bold">Profile Settings</h1>
        <Card>
          <CardHeader><CardTitle>Account Information</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={saveProfile} className="space-y-4">
              <div><label className="text-sm font-medium">Email</label><Input value={user?.email || ""} disabled /></div>
              <div><label className="text-sm font-medium">Full Name</label><Input value={fullName} onChange={(e) => setFullName(e.target.value)} required /></div>
              <div><label className="text-sm font-medium">Phone Number</label><Input value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
              <Button type="submit">Save Changes</Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Change Password</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={changePwd} className="space-y-4">
              <Input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} placeholder="Current password" />
              <Input type="password" required minLength={6} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="New password" />
              <Button type="submit" variant="outline">Update Password</Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </RoleGuard>
  );
}
