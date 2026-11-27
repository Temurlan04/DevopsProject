"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { eventService } from "@/services/api.service";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatDateTime } from "@/lib/utils";

export default function OrganizerEventsPage() {
  const qc = useQueryClient();
  const { data } = useQuery({
    queryKey: ["organizer-events"],
    queryFn: () => eventService.list({ organizer_only: true, page_size: 50 }),
  });

  const publishMut = useMutation({
    mutationFn: (id: string) => eventService.publish(id),
    onSuccess: () => { toast.success("Event published!"); qc.invalidateQueries({ queryKey: ["organizer-events"] }); },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const cancelMut = useMutation({
    mutationFn: (id: string) => eventService.cancel(id),
    onSuccess: () => { toast.success("Event cancelled"); qc.invalidateQueries({ queryKey: ["organizer-events"] }); },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => eventService.remove(id),
    onSuccess: () => { toast.success("Event deleted"); qc.invalidateQueries({ queryKey: ["organizer-events"] }); },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Manage Events</h1>
        <Link href="/organizer/events/new"><Button>Create Event</Button></Link>
      </div>
      <div className="space-y-3">
        {(data?.items || []).map((ev) => (
          <Card key={ev.id}>
            <CardContent className="p-5 flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="font-semibold">{ev.title}</h3>
                  <StatusBadge status={ev.status} />
                </div>
                <p className="text-xs text-muted-foreground mt-1">{ev.category} · {formatDateTime(ev.start_datetime)}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {ev.status === "draft" && <Button size="sm" onClick={() => publishMut.mutate(ev.id)}>Publish</Button>}
                <Link href={`/organizer/events/${ev.id}/edit`}><Button size="sm" variant="outline">Edit</Button></Link>
                <Link href={`/organizer/events/${ev.id}/bookings`}><Button size="sm" variant="outline">Bookings</Button></Link>
                {ev.status === "published" && <Button size="sm" variant="ghost" onClick={() => cancelMut.mutate(ev.id)}>Cancel</Button>}
                <Button size="sm" variant="destructive" onClick={() => deleteMut.mutate(ev.id)}>Delete</Button>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
