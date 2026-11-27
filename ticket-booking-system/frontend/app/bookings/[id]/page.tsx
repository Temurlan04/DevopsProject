"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { RoleGuard } from "@/components/shared/role-guard";
import { bookingService, paymentService } from "@/services/api.service";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export default function BookingDetailsPage() {
  const params = useParams<{ id: string }>();
  const queryClient = useQueryClient();

  const { data: booking } = useQuery({ queryKey: ["booking", params.id], queryFn: () => bookingService.get(params.id) });
  const { data: payments = [] } = useQuery({ queryKey: ["my-payments"], queryFn: paymentService.list });

  const relatedPayment = payments.find((p) => p.booking_id === params.id && p.status === "successful");

  const cancelMutation = useMutation({
    mutationFn: () => bookingService.cancel(params.id),
    onSuccess: () => {
      toast.success("Booking cancelled.");
      queryClient.invalidateQueries({ queryKey: ["booking", params.id] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const refundMutation = useMutation({
    mutationFn: () => paymentService.refund(relatedPayment!.id),
    onSuccess: () => {
      toast.success("Refund processed successfully.");
      queryClient.invalidateQueries({ queryKey: ["booking", params.id] });
      queryClient.invalidateQueries({ queryKey: ["my-payments"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  if (!booking) return <div className="mx-auto max-w-3xl p-10">Loading booking...</div>;

  return (
    <RoleGuard>
      <div className="mx-auto max-w-3xl px-4 py-10 space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold">Booking {booking.booking_reference}</h1>
            <p className="text-sm text-muted-foreground">{booking.event_title} · {booking.venue_name}</p>
          </div>
          <StatusBadge status={booking.status} />
        </div>

        <Card>
          <CardHeader><CardTitle>Reserved Seats</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {booking.items.map((item) => (
              <div key={item.id} className="flex justify-between text-sm border-b border-border pb-2">
                <span>{item.section} · Row {item.row_name}, Seat {item.seat_number} ({item.category_name})</span>
                <span className="font-medium">{formatCurrency(item.price, booking.currency)}</span>
              </div>
            ))}
            <div className="pt-2 space-y-1 text-sm">
              <div className="flex justify-between text-muted-foreground"><span>Created</span><span>{formatDateTime(booking.created_at)}</span></div>
              <div className="flex justify-between font-bold text-base"><span>Total</span><span>{formatCurrency(booking.total_amount, booking.currency)}</span></div>
            </div>
            <div className="flex flex-wrap gap-3 pt-4">
              {booking.status === "confirmed" && (
                <Link href="/tickets"><Button>View Tickets</Button></Link>
              )}
              {booking.status === "pending" && (
                <Link href={`/checkout/${booking.id}`}><Button>Proceed to Payment</Button></Link>
              )}
              {relatedPayment && booking.status === "confirmed" && (
                <Button variant="outline" onClick={() => refundMutation.mutate()} disabled={refundMutation.isPending}>
                  Request Refund
                </Button>
              )}
              {booking.status === "pending" && (
                <Button variant="destructive" onClick={() => cancelMutation.mutate()} disabled={cancelMutation.isPending}>
                  Cancel Reservation
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </RoleGuard>
  );
}
