import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function AboutPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-12 space-y-6">
      <h1 className="text-3xl font-bold">About Ticket Booking System</h1>
      <p className="text-muted-foreground leading-relaxed">
        Ticket Booking System connects audiences with concerts, tech conferences, sports, and live theater.
        Built for reliability, our platform provides real-time interactive seating maps, conflict-free temporary seat locks,
        flexible payment providers, and instant QR code tickets.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>For Attendees</CardTitle></CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Pick exact seats, complete checkout within a guaranteed 10-minute reservation window, and download PDF/QR tickets anytime.
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>For Organizers</CardTitle></CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Design venue seating layouts, publish events, monitor real-time bookings and revenue, and validate tickets at the door.
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
