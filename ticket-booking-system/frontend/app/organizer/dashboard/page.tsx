"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { adminService, eventService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { formatCurrency } from "@/lib/utils";

export default function OrganizerDashboardPage() {
  const { data: eventsData } = useQuery({
    queryKey: ["organizer-events"],
    queryFn: () => eventService.list({ organizer_only: true, page_size: 50 }),
  });
  const { data: report } = useQuery({ queryKey: ["organizer-report"], queryFn: adminService.reports });

  const events = eventsData?.items || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold">Organizer Dashboard</h1>
        <div className="flex gap-2">
          <Link href="/organizer/validate"><Button variant="outline">Validate Tickets</Button></Link>
          <Link href="/organizer/events/new"><Button>Create New Event</Button></Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card><CardContent className="p-5"><p className="text-xs text-muted-foreground">My Events</p><p className="text-2xl font-bold">{events.length}</p></CardContent></Card>
        <Card><CardContent className="p-5"><p className="text-xs text-muted-foreground">Published</p><p className="text-2xl font-bold">{events.filter((e) => e.status === "published").length}</p></CardContent></Card>
        <Card><CardContent className="p-5"><p className="text-xs text-muted-foreground">Total Revenue</p><p className="text-2xl font-bold">{formatCurrency(report?.total_revenue ?? 0)}</p></CardContent></Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Quick Event Overview</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          {events.slice(0, 5).map((ev) => (
            <div key={ev.id} className="flex items-center justify-between border-b border-border pb-3 last:border-0">
              <div>
                <p className="font-semibold text-sm">{ev.title}</p>
                <p className="text-xs text-muted-foreground">{ev.category} · Status: {ev.status}</p>
              </div>
              <div className="flex gap-2">
                <Link href={`/organizer/events/${ev.id}/bookings`}><Button size="sm" variant="outline">Bookings</Button></Link>
                <Link href={`/organizer/events/${ev.id}/edit`}><Button size="sm" variant="ghost">Edit</Button></Link>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
