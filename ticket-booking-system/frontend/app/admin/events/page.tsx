"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { adminService, eventService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";

export default function AdminEventApprovalPage() {
  const qc = useQueryClient();
  const { data: events = [] } = useQuery({ queryKey: ["admin-events"], queryFn: () => adminService.events() });

  const approveMut = useMutation({
    mutationFn: (id: string) => eventService.approve(id),
    onSuccess: () => { toast.success("Event approved & published!"); qc.invalidateQueries({ queryKey: ["admin-events"] }); },
  });

  const rejectMut = useMutation({
    mutationFn: (id: string) => eventService.reject(id, "Rejected by administrator"),
    onSuccess: () => { toast.info("Event rejected."); qc.invalidateQueries({ queryKey: ["admin-events"] }); },
  });

  return (
    <Card>
      <CardHeader><CardTitle>Event Moderation ({events.length})</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {events.map((ev) => (
          <div key={ev.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3 last:border-0">
            <div>
              <p className="font-semibold text-sm">{ev.title}</p>
              <p className="text-xs text-muted-foreground">{ev.category} · {ev.venue?.name}</p>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge status={ev.status} />
              {ev.status !== "published" && <Button size="sm" onClick={() => approveMut.mutate(ev.id)}>Approve</Button>}
              {ev.status !== "rejected" && <Button size="sm" variant="destructive" onClick={() => rejectMut.mutate(ev.id)}>Reject</Button>}
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
