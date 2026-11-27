"use client";

import { useQuery } from "@tanstack/react-query";
import { adminService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export default function AdminBookingsPage() {
  const { data: bookings = [] } = useQuery({ queryKey: ["admin-bookings"], queryFn: adminService.bookings });

  return (
    <Card>
      <CardHeader><CardTitle>All Bookings ({bookings.length})</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {bookings.map((b) => (
          <div key={b.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3 last:border-0 text-sm">
            <div>
              <p className="font-semibold">{b.booking_reference} — {b.event_title}</p>
              <p className="text-xs text-muted-foreground">{b.items.length} seat(s) · {formatDateTime(b.created_at)}</p>
            </div>
            <div className="flex items-center gap-3">
              <span className="font-semibold">{formatCurrency(b.total_amount, b.currency)}</span>
              <StatusBadge status={b.status} />
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
