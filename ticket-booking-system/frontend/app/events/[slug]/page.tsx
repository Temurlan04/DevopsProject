"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Calendar, Globe, MapPin, Share2, Ticket, Users } from "lucide-react";
import { toast } from "sonner";
import { eventService } from "@/services/api.service";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export default function EventDetailsPage() {
  const params = useParams<{ slug: string }>();
  const { data: event, isLoading } = useQuery({
    queryKey: ["event", params.slug],
    queryFn: () => eventService.get(params.slug),
  });

  const handleShare = () => {
    if (typeof window !== "undefined") {
      navigator.clipboard.writeText(window.location.href);
      toast.success("Event link copied to clipboard!");
    }
  };

  if (isLoading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10 space-y-6">
        <Skeleton className="h-80 w-full rounded-xl" />
        <Skeleton className="h-40 w-full rounded-xl" />
      </div>
    );
  }

  if (!event) {
    return <div className="mx-auto max-w-3xl px-4 py-16 text-center">Event not found.</div>;
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      {/* Banner */}
      <div className="overflow-hidden rounded-2xl border border-border bg-card">
        <div className="h-64 sm:h-96 w-full bg-muted relative">
          {event.image_url && <img src={event.image_url} alt={event.title} className="h-full w-full object-cover" />}
          <div className="absolute top-4 left-4 flex gap-2">
            <Badge className="bg-background/90 text-foreground">{event.category}</Badge>
            {event.age_limit ? <Badge className="bg-background/90 text-foreground">{event.age_limit}+</Badge> : null}
          </div>
        </div>
        <div className="p-6 sm:p-8 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="space-y-2">
            <h1 className="text-2xl sm:text-3xl font-bold">{event.title}</h1>
            <div className="flex flex-wrap gap-4 text-sm text-muted-foreground">
              <span className="flex items-center gap-1.5"><Calendar className="h-4 w-4 text-primary" /> {formatDateTime(event.start_datetime)}</span>
              {event.venue && <span className="flex items-center gap-1.5"><MapPin className="h-4 w-4 text-primary" /> {event.venue.name}, {event.venue.city}</span>}
              <span className="flex items-center gap-1.5"><Globe className="h-4 w-4 text-primary" /> {event.language}</span>
              <span className="flex items-center gap-1.5"><Users className="h-4 w-4 text-primary" /> {event.available_seats_count ?? 0} seats available</span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="icon" onClick={handleShare} title="Share event link">
              <Share2 className="h-4 w-4" />
            </Button>
            <Link href={`/events/${event.slug}/seats`}>
              <Button size="lg"><Ticket className="h-4 w-4" /> Select Seats</Button>
            </Link>
          </div>
        </div>
      </div>

      {/* Content Grid */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader><CardTitle>About this Event</CardTitle></CardHeader>
            <CardContent className="space-y-4 text-sm leading-relaxed text-muted-foreground">
              <p className="whitespace-pre-line text-foreground">{event.description}</p>
              {event.terms_and_conditions && (
                <div className="rounded-lg bg-muted/50 p-4">
                  <h4 className="font-semibold text-foreground mb-1">Terms & Conditions</h4>
                  <p>{event.terms_and_conditions}</p>
                </div>
              )}
            </CardContent>
          </Card>

          {event.venue && (
            <Card>
              <CardHeader><CardTitle>Venue Information</CardTitle></CardHeader>
              <CardContent className="text-sm space-y-1">
                <p className="font-semibold">{event.venue.name}</p>
                <p className="text-muted-foreground">{event.venue.address}, {event.venue.city}, {event.venue.country}</p>
                {event.venue.description && <p className="pt-2 text-muted-foreground">{event.venue.description}</p>}
              </CardContent>
            </Card>
          )}
        </div>

        <Card className="h-fit">
          <CardHeader><CardTitle>Ticket Categories</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {event.ticket_categories.map((cat) => (
              <div key={cat.id} className="flex items-center justify-between rounded-lg border border-border p-3">
                <div>
                  <p className="font-medium text-sm">{cat.name}</p>
                  {cat.description && <p className="text-xs text-muted-foreground">{cat.description}</p>}
                </div>
                <span className="font-bold text-sm">{formatCurrency(cat.price, cat.currency)}</span>
              </div>
            ))}
            <Link href={`/events/${event.slug}/seats`} className="block pt-2">
              <Button className="w-full" size="lg">Choose Your Seats</Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
