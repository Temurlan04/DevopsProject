"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { adminService, paymentService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/status-badge";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export default function AdminPaymentsPage() {
  const qc = useQueryClient();
  const { data: payments = [] } = useQuery({ queryKey: ["admin-payments"], queryFn: () => adminService.payments() });

  const refundMut = useMutation({
    mutationFn: (id: string) => paymentService.refund(id, "Admin issued refund"),
    onSuccess: () => { toast.success("Payment refunded"); qc.invalidateQueries({ queryKey: ["admin-payments"] }); },
  });

  return (
    <Card>
      <CardHeader><CardTitle>Payments ({payments.length})</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {payments.map((p) => (
          <div key={p.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3 last:border-0 text-sm">
            <div>
              <p className="font-mono font-semibold">{p.transaction_id}</p>
              <p className="text-xs text-muted-foreground">Provider: {p.provider} · {formatDateTime(p.created_at)}</p>
            </div>
            <div className="flex items-center gap-3">
              <span className="font-semibold">{formatCurrency(p.amount, p.currency)}</span>
              <StatusBadge status={p.status} />
              {p.status === "successful" && <Button size="sm" variant="outline" onClick={() => refundMut.mutate(p.id)}>Refund</Button>}
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
