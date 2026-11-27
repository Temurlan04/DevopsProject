"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { RoleGuard } from "@/components/shared/role-guard";
import { bookingService } from "@/services/api.service";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export default function MyBookingsPage() {
  const { data: bookings = [], isLoading } = useQuery({ queryKey: ["my-bookings"], queryFn: bookingService.list });

  return (
    <RoleGuard>
      <div className="mx-auto max-w-5xl px-4 py-10 space-y-6">
        <h1 className="text-3xl font-bold">My Bookings</h1>
        {isLoading ? (
          <p className="text-muted-foreground">Loading bookings...</p>
        ) : bookings.length === 0 ? (
          <Card><CardContent className="p-10 text-center text-muted-foreground">You haven&apos;t booked any events yet.</CardContent></Card>
        ) : (
          <div className="space-y-4">
            {bookings.map((b) => (
              <Card key={b.id}>
                <CardContent className="p-5 flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <p className="font-semibold text-base">{b.event_title}</p>
                    <p className="text-xs text-muted-foreground">
                      Ref: {b.booking_reference} · {b.items.length} seat(s) · {formatDateTime(b.created_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-bold">{formatCurrency(b.total_amount, b.currency)}</span>
                    <StatusBadge status={b.status} />
                    <Link href={b.status === "pending" ? `/checkout/${b.id}` : `/bookings/${b.id}`}>
                      <Button size="sm" variant="outline">{b.status === "pending" ? "Pay Now" : "View"}</Button>
                    </Link>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </RoleGuard>
  );
}
