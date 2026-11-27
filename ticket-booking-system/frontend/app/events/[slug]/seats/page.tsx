"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { bookingService, eventService } from "@/services/api.service";
import { useAuth } from "@/hooks/use-auth";
import { SeatMap } from "@/features/seating/seat-map";
import type { EventSeat } from "@/types";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatCurrency } from "@/lib/utils";

export default function SeatSelectionPage() {
  const params = useParams<{ slug: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [selectedSeats, setSelectedSeats] = useState<EventSeat[]>([]);

  const { data: event } = useQuery({
    queryKey: ["event", params.slug],
    queryFn: () => eventService.get(params.slug),
  });

  const { data: seats = [], isLoading, refetch } = useQuery({
    queryKey: ["event-seats", params.slug],
    queryFn: () => eventService.getSeats(params.slug),
    refetchInterval: 15_000,
  });

  const toggleSeat = (seat: EventSeat) => {
    setSelectedSeats((prev) => {
      const exists = prev.some((s) => s.id === seat.id);
      if (exists) return prev.filter((s) => s.id !== seat.id);
      if (prev.length >= 8) {
        toast.warning("You can select up to 8 seats per booking.");
        return prev;
      }
      return [...prev, seat];
    });
  };

  const reserveMutation = useMutation({
    mutationFn: () =>
      bookingService.create({
        event_id: event!.id,
        seats: selectedSeats.map((s) => ({ seat_id: s.id, ticket_category_id: s.ticket_category_id })),
      }),
    onSuccess: (booking) => {
      toast.success("Seats reserved for 10 minutes!");
      router.push(`/checkout/${booking.id}`);
    },
    onError: (err) => {
      toast.error(extractErrorMessage(err, "Could not reserve seats"));
      refetch();
    },
  });

  const subtotal = selectedSeats.reduce((acc, s) => acc + Number(s.price || 0), 0);
  const serviceFee = Number((subtotal * 0.05).toFixed(2));
  const total = subtotal + serviceFee;

  const handleContinue = () => {
    if (!user) {
      toast.info("Please log in to reserve seats.");
      router.push("/login");
      return;
    }
    reserveMutation.mutate();
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold">{event?.title || "Select Seats"}</h1>
        <p className="text-sm text-muted-foreground">Click green available seats to select. Selected seats are held for 10 minutes once you proceed.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardContent className="p-6">
            {isLoading ? (
              <Skeleton className="h-96 w-full" />
            ) : (
              <SeatMap
                seats={seats}
                selectedIds={selectedSeats.map((s) => s.id)}
                onToggleSeat={toggleSeat}
              />
            )}
          </CardContent>
        </Card>

        <Card className="h-fit">
          <CardHeader><CardTitle>Selected Seats ({selectedSeats.length})</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            {selectedSeats.length === 0 ? (
              <p className="text-sm text-muted-foreground">No seats selected yet.</p>
            ) : (
              <div className="space-y-2">
                {selectedSeats.map((s) => (
                  <div key={s.id} className="flex items-center justify-between text-sm rounded-md bg-muted/50 px-3 py-2">
                    <span>Row {s.row_name}, Seat {s.seat_number} <span className="text-xs text-muted-foreground">({s.seat_type})</span></span>
                    <span className="font-medium">{formatCurrency(s.price, s.currency)}</span>
                  </div>
                ))}
              </div>
            )}

            <div className="border-t border-border pt-3 space-y-1.5 text-sm">
              <div className="flex justify-between text-muted-foreground"><span>Subtotal</span><span>{formatCurrency(subtotal)}</span></div>
              <div className="flex justify-between text-muted-foreground"><span>Service Fee (5%)</span><span>{formatCurrency(serviceFee)}</span></div>
              <div className="flex justify-between font-bold text-base pt-1"><span>Total</span><span>{formatCurrency(total)}</span></div>
            </div>

            <Button
              className="w-full"
              size="lg"
              disabled={selectedSeats.length === 0 || reserveMutation.isPending}
              onClick={handleContinue}
            >
              {reserveMutation.isPending ? "Reserving Seats..." : "Reserve & Go to Checkout"}
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
