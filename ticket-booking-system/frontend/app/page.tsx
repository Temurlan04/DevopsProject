"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CalendarCheck, QrCode, ShieldCheck, Ticket } from "lucide-react";
import { eventService } from "@/services/api.service";
import { EventCard } from "@/features/events/event-card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

export default function HomePage() {
  const { data, isLoading } = useQuery({
    queryKey: ["events", "home"],
    queryFn: () => eventService.list({ page: 1, page_size: 6, sort_by: "date" }),
  });

  return (
    <div>
      {/* Hero */}
      <section className="border-b border-border bg-gradient-to-b from-primary/5 to-background">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 text-center space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/10 px-4 py-1.5 text-xs font-medium text-primary">
            <Ticket className="h-3.5 w-3.5" /> Live Concerts, Conferences & Shows
          </div>
          <h1 className="mx-auto max-w-3xl text-4xl font-bold tracking-tight sm:text-5xl">
            Book your favorite seats in seconds
          </h1>
          <p className="mx-auto max-w-2xl text-base text-muted-foreground sm:text-lg">
            Browse upcoming events, choose exact seats on an interactive seating map, and receive downloadable QR tickets immediately after checkout.
          </p>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <Link href="/events">
              <Button size="lg">
                Browse Events <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link href="/register">
              <Button size="lg" variant="outline">Create Account</Button>
            </Link>
          </div>
        </div>
      </section>

      {/* Upcoming Events */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8 space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-2xl font-bold">Upcoming Events</h2>
            <p className="text-sm text-muted-foreground">Handpicked live experiences open for booking right now</p>
          </div>
          <Link href="/events">
            <Button variant="ghost">View all <ArrowRight className="h-4 w-4" /></Button>
          </Link>
        </div>

        {isLoading ? (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => <Skeleton key={i} className="h-80 rounded-xl" />)}
          </div>
        ) : data?.items.length ? (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((event) => <EventCard key={event.id} event={event} />)}
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-border p-12 text-center text-muted-foreground">
            No upcoming events published yet.
          </div>
        )}
      </section>

      {/* Feature Highlights */}
      <section className="border-t border-border bg-muted/20">
        <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8 grid gap-6 md:grid-cols-3">
          <div className="rounded-xl border border-border bg-card p-6 space-y-2">
            <CalendarCheck className="h-6 w-6 text-primary" />
            <h3 className="font-semibold">10-Minute Seat Hold</h3>
            <p className="text-sm text-muted-foreground">Selected seats are temporarily locked while you complete checkout so nobody takes them.</p>
          </div>
          <div className="rounded-xl border border-border bg-card p-6 space-y-2">
            <QrCode className="h-6 w-6 text-primary" />
            <h3 className="font-semibold">Instant QR & PDF Tickets</h3>
            <p className="text-sm text-muted-foreground">Every confirmed booking generates unique QR tickets ready to scan at the venue gate.</p>
          </div>
          <div className="rounded-xl border border-border bg-card p-6 space-y-2">
            <ShieldCheck className="h-6 w-6 text-primary" />
            <h3 className="font-semibold">Easy Refunds & Management</h3>
            <p className="text-sm text-muted-foreground">Track bookings, manage events, validate entry tickets, and export reports in one place.</p>
          </div>
        </div>
      </section>
    </div>
  );
}
