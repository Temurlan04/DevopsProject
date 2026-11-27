"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Calendar, Ticket, CreditCard } from "lucide-react";
import { RoleGuard } from "@/components/shared/role-guard";
import { bookingService, ticketService } from "@/services/api.service";
import { useAuth } from "@/hooks/use-auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export default function CustomerDashboardPage() {
  const { user } = useAuth();
  const { data: bookings = [] } = useQuery({ queryKey: ["my-bookings"], queryFn: bookingService.list });
  const { data: tickets = [] } = useQuery({ queryKey: ["my-tickets"], queryFn: ticketService.list });

  return (
    <RoleGuard>
      <div className="mx-auto max-w-6xl px-4 py-10 space-y-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold">Welcome, {user?.full_name}</h1>
            <p className="text-muted-foreground">Manage your bookings, tickets, and profile.</p>
          </div>
          <Link href="/events"><Button>Browse Upcoming Events</Button></Link>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <Card>
            <CardContent className="p-6 flex items-center gap-4">
              <Calendar className="h-8 w-8 text-primary" />
              <div>
                <p className="text-xs text-muted-foreground">Total Bookings</p>
                <p className="text-2xl font-bold">{bookings.length}</p>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-6 flex items-center gap-4">
              <Ticket className="h-8 w-8 text-emerald-600" />
              <div>
                <p className="text-xs text-muted-foreground">Active Tickets</p>
                <p className="text-2xl font-bold">{tickets.filter((t) => t.status === "valid").length}</p>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-6 flex items-center gap-4">
              <CreditCard className="h-8 w-8 text-amber-500" />
              <div>
                <p className="text-xs text-muted-foreground">Pending Reservations</p>
                <p className="text-2xl font-bold">{bookings.filter((b) => b.status === "pending").length}</p>
              </div>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle>Recent Bookings</CardTitle>
            <Link href="/bookings"><Button variant="ghost" size="sm">View All</Button></Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {bookings.slice(0, 5).map((b) => (
              <div key={b.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border p-4">
                <div>
                  <p className="font-semibold">{b.event_title || "Event"}</p>
                  <p className="text-xs text-muted-foreground">Ref: {b.booking_reference} · {formatDateTime(b.created_at)}</p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-semibold text-sm">{formatCurrency(b.total_amount, b.currency)}</span>
                  <StatusBadge status={b.status} />
                  <Link href={b.status === "pending" ? `/checkout/${b.id}` : `/bookings/${b.id}`}>
                    <Button size="sm" variant="outline">{b.status === "pending" ? "Resume Checkout" : "Details"}</Button>
                  </Link>
                </div>
              </div>
            ))}
            {bookings.length === 0 && <p className="text-sm text-muted-foreground text-center py-6">No bookings yet.</p>}
          </CardContent>
        </Card>
      </div>
    </RoleGuard>
  );
}
