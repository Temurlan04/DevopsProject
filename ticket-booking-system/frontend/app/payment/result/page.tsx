"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, XCircle } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

function PaymentResultInner() {
  const params = useSearchParams();
  const status = params.get("status") || "successful";
  const tx = params.get("tx");
  const isSuccess = status === "successful";

  return (
    <Card className="text-center">
      <CardContent className="p-10 space-y-5">
        {isSuccess ? (
          <CheckCircle2 className="mx-auto h-16 w-16 text-emerald-500" />
        ) : (
          <XCircle className="mx-auto h-16 w-16 text-destructive" />
        )}
        <h1 className="text-2xl font-bold">{isSuccess ? "Payment Successful!" : "Payment Failed"}</h1>
        <p className="text-sm text-muted-foreground">
          {isSuccess
            ? "Your booking is confirmed and your digital QR tickets have been issued."
            : "Your payment did not go through and the temporary seat lock has been released."}
        </p>
        {tx && <p className="text-xs font-mono bg-muted inline-block px-3 py-1 rounded">Transaction: {tx}</p>}
        <div className="flex justify-center gap-3 pt-2">
          {isSuccess ? (
            <Link href="/tickets"><Button size="lg">View My Tickets</Button></Link>
          ) : (
            <Link href="/events"><Button size="lg">Browse Events Again</Button></Link>
          )}
          <Link href="/bookings"><Button size="lg" variant="outline">My Bookings</Button></Link>
        </div>
      </CardContent>
    </Card>
  );
}

export default function PaymentResultPage() {
  return (
    <div className="mx-auto max-w-lg px-4 py-16">
      <Suspense fallback={<div>Loading...</div>}><PaymentResultInner /></Suspense>
    </div>
  );
}
