import Link from "next/link";
import { Calendar, MapPin, Users } from "lucide-react";
import type { EventItem } from "@/types";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export function EventCard({ event }: { event: EventItem }) {
  return (
    <Card className="overflow-hidden flex flex-col hover:shadow-md transition-shadow">
      <div className="relative h-48 w-full bg-muted overflow-hidden">
        {event.image_url ? (
          <img
            src={event.image_url}
            alt={event.title}
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="flex h-full items-center justify-center text-muted-foreground text-sm">
            No Event Image
          </div>
        )}
        <div className="absolute top-3 left-3">
          <Badge className="bg-background/90 text-foreground backdrop-blur border-0">{event.category}</Badge>
        </div>
      </div>
      <CardContent className="pt-4 flex-1 space-y-2">
        <Link href={`/events/${event.slug}`} className="block font-semibold text-base hover:text-primary line-clamp-1">
          {event.title}
        </Link>
        <p className="text-sm text-muted-foreground line-clamp-2">{event.description}</p>
        <div className="pt-2 space-y-1 text-xs text-muted-foreground">
          <div className="flex items-center gap-1.5">
            <Calendar className="h-3.5 w-3.5 text-primary" />
            <span>{formatDateTime(event.start_datetime)}</span>
          </div>
          {event.venue && (
            <div className="flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 text-primary" />
              <span>{event.venue.name}, {event.venue.city}</span>
            </div>
          )}
          {typeof event.available_seats_count === "number" && (
            <div className="flex items-center gap-1.5">
              <Users className="h-3.5 w-3.5 text-primary" />
              <span>{event.available_seats_count} seats left</span>
            </div>
          )}
        </div>
      </CardContent>
      <CardFooter className="justify-between border-t border-border pt-4">
        <div>
          <span className="text-xs text-muted-foreground block">From</span>
          <span className="font-bold text-base">
            {event.min_price != null ? formatCurrency(event.min_price) : "Free"}
          </span>
        </div>
        <Link href={`/events/${event.slug}`}>
          <Button size="sm">View Event</Button>
        </Link>
      </CardFooter>
    </Card>
  );
}
