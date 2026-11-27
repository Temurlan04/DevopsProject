"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { RoleGuard } from "@/components/shared/role-guard";
import { ticketService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export default function TicketDetailsPage() {
  const params = useParams<{ id: string }>();
  const { data: ticket } = useQuery({ queryKey: ["ticket", params.id], queryFn: () => ticketService.get(params.id) });

  if (!ticket) return <div className="mx-auto max-w-xl p-10">Loading ticket...</div>;

  return (
    <RoleGuard>
      <div className="mx-auto max-w-lg px-4 py-10">
        <Card>
          <CardHeader className="text-center border-b border-border">
            <div className="flex justify-center mb-2"><StatusBadge status={ticket.status} /></div>
            <CardTitle className="text-2xl">{ticket.event_title}</CardTitle>
            <p className="text-sm text-muted-foreground">{formatDateTime(ticket.event_start_datetime)}</p>
          </CardHeader>
          <CardContent className="p-6 space-y-6">
            {ticket.qr_image_base64 && (
              <div className="flex flex-col items-center gap-2">
                <img src={ticket.qr_image_base64} alt="QR Code" className="h-52 w-52 rounded-xl border border-border bg-white p-2" />
                <p className="text-xs font-mono text-muted-foreground">{ticket.ticket_number}</p>
              </div>
            )}

            <div className="grid grid-cols-2 gap-3 text-sm border-t border-border pt-4">
              <div><span className="text-xs text-muted-foreground block">Venue</span><span className="font-medium">{ticket.venue_name}</span></div>
              <div><span className="text-xs text-muted-foreground block">Seat</span><span className="font-medium">{ticket.section} · Row {ticket.row_name} #{ticket.seat_number}</span></div>
              <div><span className="text-xs text-muted-foreground block">Category</span><span className="font-medium">{ticket.category_name}</span></div>
              <div><span className="text-xs text-muted-foreground block">Price</span><span className="font-medium">{formatCurrency(ticket.price, ticket.currency)}</span></div>
              <div><span className="text-xs text-muted-foreground block">Booking Ref</span><span className="font-medium">{ticket.booking_reference}</span></div>
              <div><span className="text-xs text-muted-foreground block">Holder</span><span className="font-medium">{ticket.holder_name}</span></div>
            </div>

            <Button className="w-full" size="lg" onClick={() => ticketService.downloadPdf(ticket.id, ticket.ticket_number)}>
              <Download className="h-4 w-4" /> Download PDF Ticket
            </Button>
          </CardContent>
        </Card>
      </div>
    </RoleGuard>
  );
}
