"use client";

import { useQuery } from "@tanstack/react-query";
import { adminService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatCurrency } from "@/lib/utils";

export default function OrganizerRevenuePage() {
  const { data } = useQuery({ queryKey: ["revenue-report"], queryFn: adminService.reports });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Revenue Overview</h1>
      <Card>
        <CardHeader><CardTitle>Total Confirmed Revenue: {formatCurrency(data?.total_revenue ?? 0)}</CardTitle></CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="border-b border-border text-muted-foreground">
              <tr><th className="py-2">Event</th><th className="py-2">Bookings</th><th className="py-2">Tickets Sold</th><th className="py-2 text-right">Revenue</th></tr>
            </thead>
            <tbody>
              {(data?.events || []).map((row) => (
                <tr key={row.event_id} className="border-b border-border last:border-0">
                  <td className="py-2.5 font-medium">{row.event_title}</td>
                  <td className="py-2.5">{row.confirmed_bookings}</td>
                  <td className="py-2.5">{row.tickets_sold}</td>
                  <td className="py-2.5 text-right font-semibold">{formatCurrency(row.revenue)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
