"use client";

import { useQuery } from "@tanstack/react-query";
import { adminService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export default function AdminRefundsPage() {
  const { data: payments = [] } = useQuery({ queryKey: ["admin-refunds"], queryFn: () => adminService.payments("refunded") });

  return (
    <Card>
      <CardHeader><CardTitle>Refunded Transactions ({payments.length})</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {payments.map((p) => (
          <div key={p.id} className="flex items-center justify-between border-b border-border pb-3 last:border-0 text-sm">
            <div>
              <p className="font-mono font-semibold">{p.transaction_id}</p>
              <p className="text-xs text-muted-foreground">Refunded: {formatDateTime(p.refunded_at)}</p>
            </div>
            <div className="flex items-center gap-3">
              <span className="font-semibold">{formatCurrency(p.amount, p.currency)}</span>
              <StatusBadge status={p.status} />
            </div>
          </div>
        ))}
        {payments.length === 0 && <p className="text-sm text-muted-foreground py-6 text-center">No refunds processed yet.</p>}
      </CardContent>
    </Card>
  );
}
