import { Badge } from "@/components/ui/badge";

const map: Record<string, "success" | "warning" | "danger" | "default" | "secondary"> = {
  published: "success",
  confirmed: "success",
  successful: "success",
  valid: "success",
  active: "success",
  pending: "warning",
  pending_approval: "warning",
  processing: "warning",
  reserved: "warning",
  draft: "secondary",
  used: "default",
  completed: "default",
  cancelled: "danger",
  rejected: "danger",
  failed: "danger",
  expired: "danger",
  refunded: "secondary",
};

export function StatusBadge({ status }: { status: string }) {
  return <Badge variant={map[status] || "secondary"}>{status.replaceAll("_", " ")}</Badge>;
}
