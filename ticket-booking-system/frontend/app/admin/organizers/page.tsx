"use client";

import { useQuery } from "@tanstack/react-query";
import { adminService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/shared/status-badge";

export default function AdminOrganizersPage() {
  const { data: organizers = [] } = useQuery({ queryKey: ["admin-organizers"], queryFn: () => adminService.users("organizer") });

  return (
    <Card>
      <CardHeader><CardTitle>Organizers ({organizers.length})</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {organizers.map((o) => (
          <div key={o.id} className="flex items-center justify-between border-b border-border pb-3 last:border-0 text-sm">
            <div>
              <p className="font-semibold">{o.full_name}</p>
              <p className="text-xs text-muted-foreground">{o.email} · {o.phone_number || "No phone"}</p>
            </div>
            <StatusBadge status={o.is_active ? "active" : "cancelled"} />
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
