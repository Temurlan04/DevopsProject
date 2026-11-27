"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { adminService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";

export default function AdminUsersPage() {
  const qc = useQueryClient();
  const { data: users = [] } = useQuery({ queryKey: ["admin-users"], queryFn: () => adminService.users() });

  const toggleMut = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) => adminService.updateUserStatus(id, { is_active }),
    onSuccess: () => { toast.success("User status updated"); qc.invalidateQueries({ queryKey: ["admin-users"] }); },
  });

  return (
    <Card>
      <CardHeader><CardTitle>All Users ({users.length})</CardTitle></CardHeader>
      <CardContent className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="border-b border-border text-muted-foreground">
            <tr><th className="py-2">Name</th><th className="py-2">Email</th><th className="py-2">Role</th><th className="py-2">Status</th><th className="py-2 text-right">Action</th></tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-b border-border last:border-0">
                <td className="py-2.5 font-medium">{u.full_name}</td>
                <td className="py-2.5">{u.email}</td>
                <td className="py-2.5 capitalize">{u.role}</td>
                <td className="py-2.5"><StatusBadge status={u.is_active ? "active" : "cancelled"} /></td>
                <td className="py-2.5 text-right">
                  <Button size="sm" variant="outline" onClick={() => toggleMut.mutate({ id: u.id, is_active: !u.is_active })}>
                    {u.is_active ? "Block" : "Unblock"}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </CardContent>
    </Card>
  );
}
