"use client";

import { useQuery } from "@tanstack/react-query";
import { adminService } from "@/services/api.service";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatDateTime } from "@/lib/utils";

export default function AdminAuditLogsPage() {
  const { data: logs = [] } = useQuery({ queryKey: ["admin-audit-logs"], queryFn: adminService.auditLogs });

  return (
    <Card>
      <CardHeader><CardTitle>Audit Logs</CardTitle></CardHeader>
      <CardContent className="space-y-2.5">
        {logs.map((log) => (
          <div key={log.id} className="rounded-lg border border-border p-3 text-xs flex flex-wrap justify-between gap-2">
            <div>
              <span className="font-mono font-semibold text-primary">{log.action}</span>
              <span className="text-muted-foreground ml-2">{log.resource_type} ({log.resource_id || "-"})</span>
            </div>
            <span className="text-muted-foreground">{formatDateTime(log.created_at)}</span>
          </div>
        ))}
        {logs.length === 0 && <p className="text-sm text-muted-foreground py-6 text-center">No audit entries recorded yet.</p>}
      </CardContent>
    </Card>
  );
}
