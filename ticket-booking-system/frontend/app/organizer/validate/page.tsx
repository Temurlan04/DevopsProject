"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, QrCode, XCircle } from "lucide-react";
import { toast } from "sonner";
import { eventService, ticketService } from "@/services/api.service";
import { extractErrorMessage } from "@/lib/axios";
import type { Ticket } from "@/types";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

export default function TicketValidationPage() {
  const [code, setCode] = useState("");
  const [eventId, setEventId] = useState("");
  const [result, setResult] = useState<{ valid: boolean; reason: string; ticket: Ticket | null } | null>(null);
  const [loading, setLoading] = useState(false);

  const { data: eventsData } = useQuery({
    queryKey: ["val-events"],
    queryFn: () => eventService.list({ page_size: 50 }),
  });

  const handleValidate = async (markAsUsed: boolean) => {
    if (!code.trim()) return;
    setLoading(true);
    try {
      const res = await ticketService.validate(code.trim(), eventId || undefined, markAsUsed);
      setResult(res);
      if (res.valid) toast.success(res.reason);
      else toast.error(res.reason);
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><QrCode className="h-5 w-5 text-primary" /> Ticket Entry Validation</CardTitle>
          <CardDescription>Scan a QR code or enter a ticket number (e.g. TKT-XXXX) to verify and check in attendees.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <label className="text-sm font-medium">Filter by Event (optional)</label>
            <select value={eventId} onChange={(e) => setEventId(e.target.value)} className="mt-1 h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="">Any Event</option>
              {(eventsData?.items || []).map((ev) => <option key={ev.id} value={ev.id}>{ev.title}</option>)}
            </select>
          </div>
          <div>
            <label className="text-sm font-medium">Ticket Number or QR Token</label>
            <Input value={code} onChange={(e) => setCode(e.target.value)} placeholder="Paste QR payload or enter TKT-XXXXXXXX" className="mt-1 font-mono" />
          </div>
          <div className="flex gap-3">
            <Button onClick={() => handleValidate(true)} disabled={loading || !code.trim()}>Validate & Check In</Button>
            <Button variant="outline" onClick={() => handleValidate(false)} disabled={loading || !code.trim()}>Check Status Only</Button>
          </div>
        </CardContent>
      </Card>

      {result && (
        <Card className={result.valid ? "border-emerald-500/40 bg-emerald-500/5" : "border-destructive/40 bg-destructive/5"}>
          <CardContent className="p-6 flex items-start gap-4">
            {result.valid ? <CheckCircle2 className="h-8 w-8 text-emerald-500 shrink-0" /> : <XCircle className="h-8 w-8 text-destructive shrink-0" />}
            <div className="space-y-1 text-sm">
              <p className="font-bold text-base">{result.valid ? "Valid Ticket" : "Validation Failed"}</p>
              <p>{result.reason}</p>
              {result.ticket && (
                <div className="pt-2 text-xs text-muted-foreground space-y-0.5">
                  <p>Event: {result.ticket.event_title}</p>
                  <p>Seat: {result.ticket.section} · Row {result.ticket.row_name}, Seat {result.ticket.seat_number}</p>
                  <p>Attendee: {result.ticket.holder_name} · Status: {result.ticket.status}</p>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
