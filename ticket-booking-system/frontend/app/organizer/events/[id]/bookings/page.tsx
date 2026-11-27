"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { eventService } from "@/services/api.service";
import { API_URL } from "@/lib/axios";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export default function EventBookingsPage() {
  const params = useParams<{ id: string }>();
  const { data: bookings = [] } = useQuery({
    queryKey: ["event-bookings", params.id],
    queryFn: () => eventService.getEventBookings(params.id),
  });

  const exportCsv = () => {
    window.open(`${API_URL}/events/${params.id}/bookings/export`, "_blank");
  };

  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle>Event Bookings ({bookings.length})</CardTitle>
        <Button size="sm" variant="outline" onClick={exportCsv}><Download className="h-4 w-4" /> Export CSV</Button>
      </CardHeader>
      <CardContent className="space-y-3">
        {bookings.map((b) => (
          <div key={b.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3 last:border-0 text-sm">
            <div>
              <p className="font-mono font-semibold">{b.booking_reference}</p>
              <p className="text-xs text-muted-foreground">{b.items.length} seat(s) · {formatDateTime(b.created_at)}</p>
            </div>
            <div className="flex items-center gap-3">
              <span className="font-semibold">{formatCurrency(b.total_amount, b.currency)}</span>
              <StatusBadge status={b.status} />
            </div>
          </div>
        ))}
        {bookings.length === 0 && <p className="text-sm text-muted-foreground text-center py-6">No bookings for this event yet.</p>}
      </CardContent>
    </Card>
  );
}
