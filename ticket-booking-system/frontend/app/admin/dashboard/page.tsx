"use client";

import { useQuery } from "@tanstack/react-query";
import { adminService } from "@/services/api.service";
import { Card, CardContent } from "@/components/ui/card";
import { formatCurrency } from "@/lib/utils";

export default function AdminDashboardPage() {
  const { data } = useQuery({ queryKey: ["admin-dashboard"], queryFn: adminService.dashboard });

  const stats = [
    { label: "Total Users", value: data?.total_users ?? 0 },
    { label: "Organizers", value: data?.total_organizers ?? 0 },
    { label: "Total Events", value: data?.total_events ?? 0 },
    { label: "Pending Approvals", value: data?.pending_events ?? 0 },
    { label: "Total Bookings", value: data?.total_bookings ?? 0 },
    { label: "Confirmed Bookings", value: data?.confirmed_bookings ?? 0 },
    { label: "Issued Tickets", value: data?.total_tickets ?? 0 },
    { label: "Total Revenue", value: formatCurrency(data?.total_revenue ?? 0) },
  ];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">System Statistics</h1>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((s) => (
          <Card key={s.label}>
            <CardContent className="p-5">
              <p className="text-xs text-muted-foreground">{s.label}</p>
              <p className="text-2xl font-bold mt-1">{s.value}</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
