"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Download, QrCode } from "lucide-react";
import { RoleGuard } from "@/components/shared/role-guard";
import { ticketService } from "@/services/api.service";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatDateTime } from "@/lib/utils";

export default function MyTicketsPage() {
  const { data: tickets = [], isLoading } = useQuery({ queryKey: ["my-tickets"], queryFn: ticketService.list });

  return (
    <RoleGuard>
      <div className="mx-auto max-w-5xl px-4 py-10 space-y-6">
        <h1 className="text-3xl font-bold">My Tickets</h1>
        {isLoading ? (
          <p className="text-muted-foreground">Loading tickets...</p>
        ) : tickets.length === 0 ? (
          <Card><CardContent className="p-10 text-center text-muted-foreground">No tickets issued yet. Complete a booking to receive QR tickets.</CardContent></Card>
        ) : (
          <div className="grid gap-5 md:grid-cols-2">
            {tickets.map((t) => (
              <Card key={t.id} className="overflow-hidden">
                <CardContent className="p-5 flex gap-4 justify-between">
                  <div className="space-y-1.5">
                    <StatusBadge status={t.status} />
                    <h3 className="font-bold text-base">{t.event_title}</h3>
                    <p className="text-xs text-muted-foreground">{formatDateTime(t.event_start_datetime)}</p>
                    <p className="text-xs text-muted-foreground">{t.venue_name}</p>
                    <p className="text-sm font-medium pt-1">
                      {t.section} · Row {t.row_name}, Seat {t.seat_number}
                    </p>
                    <p className="text-xs font-mono text-muted-foreground">{t.ticket_number}</p>
                    <div className="flex gap-2 pt-2">
                      <Link href={`/tickets/${t.id}`}><Button size="sm" variant="outline"><QrCode className="h-3.5 w-3.5" /> View QR</Button></Link>
                      <Button size="sm" onClick={() => ticketService.downloadPdf(t.id, t.ticket_number)}>
                        <Download className="h-3.5 w-3.5" /> PDF
                      </Button>
                    </div>
                  </div>
                  {t.qr_image_base64 && (
                    <img src={t.qr_image_base64} alt="Ticket QR" className="h-28 w-28 rounded-lg border border-border bg-white p-1 shrink-0" />
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </RoleGuard>
  );
}
