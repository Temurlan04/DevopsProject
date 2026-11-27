"use client";

import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Clock, CreditCard, AlertTriangle } from "lucide-react";
import { toast } from "sonner";
import { RoleGuard } from "@/components/shared/role-guard";
import { bookingService, paymentService } from "@/services/api.service";
import { useCountdown } from "@/hooks/use-countdown";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { formatCurrency } from "@/lib/utils";

export default function CheckoutPage() {
  const params = useParams<{ bookingId: string }>();
  const router = useRouter();

  const { data: booking, isLoading } = useQuery({
    queryKey: ["booking", params.bookingId],
    queryFn: () => bookingService.get(params.bookingId),
  });

  const { formatted, isExpired } = useCountdown(booking?.expires_at);

  const payMutation = useMutation({
    mutationFn: async (outcome: "successful" | "failed") => {
      const payment = await paymentService.create(booking!.id);
      await paymentService.mockComplete(payment.id, outcome);
      return { payment, outcome };
    },
    onSuccess: ({ payment, outcome }) => {
      router.push(`/payment/result?status=${outcome}&bookingId=${booking!.id}&tx=${payment.transaction_id}`);
    },
    onError: (err) => toast.error(extractErrorMessage(err, "Payment error")),
  });

  if (isLoading) return <div className="mx-auto max-w-3xl p-10">Loading checkout...</div>;
  if (!booking) return <div className="mx-auto max-w-3xl p-10">Booking not found.</div>;

  return (
    <RoleGuard>
      <div className="mx-auto max-w-3xl px-4 py-10 space-y-6">
        {/* Countdown banner */}
        <div className={`flex items-center justify-between rounded-xl border p-4 ${isExpired ? "border-destructive bg-destructive/10 text-destructive" : "border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-300"}`}>
          <div className="flex items-center gap-2 font-medium text-sm">
            {isExpired ? <AlertTriangle className="h-5 w-5" /> : <Clock className="h-5 w-5" />}
            <span>{isExpired ? "Reservation timer expired. Seats were released." : "Your seats are temporarily reserved. Complete payment before the timer runs out."}</span>
          </div>
          <span className="text-xl font-bold font-mono">{formatted}</span>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Order Summary — {booking.event_title}</CardTitle>
            <CardDescription>Reference: {booking.booking_reference} · Venue: {booking.venue_name}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              {booking.items.map((item) => (
                <div key={item.id} className="flex justify-between text-sm rounded-lg bg-muted/40 px-3 py-2">
                  <span>{item.section} · Row {item.row_name}, Seat {item.seat_number} ({item.category_name})</span>
                  <span className="font-medium">{formatCurrency(item.price, booking.currency)}</span>
                </div>
              ))}
            </div>
            <div className="border-t border-border pt-3 space-y-1 text-sm">
              <div className="flex justify-between text-muted-foreground"><span>Subtotal</span><span>{formatCurrency(booking.subtotal, booking.currency)}</span></div>
              <div className="flex justify-between text-muted-foreground"><span>Service Fee</span><span>{formatCurrency(booking.service_fee, booking.currency)}</span></div>
              <div className="flex justify-between font-bold text-lg pt-1"><span>Total Due</span><span>{formatCurrency(booking.total_amount, booking.currency)}</span></div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><CreditCard className="h-5 w-5 text-primary" /> Mock Payment Provider</CardTitle>
            <CardDescription>Development checkout simulator (Stripe / Payme / Click / Uzum ready).</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col sm:flex-row gap-3">
            <Button
              size="lg"
              className="flex-1"
              disabled={isExpired || booking.status !== "pending" || payMutation.isPending}
              onClick={() => payMutation.mutate("successful")}
            >
              {payMutation.isPending ? "Processing..." : `Pay ${formatCurrency(booking.total_amount, booking.currency)} (Success)`}
            </Button>
            <Button
              size="lg"
              variant="outline"
              disabled={isExpired || booking.status !== "pending" || payMutation.isPending}
              onClick={() => payMutation.mutate("failed")}
            >
              Simulate Failed Payment
            </Button>
          </CardContent>
        </Card>
      </div>
    </RoleGuard>
  );
}
