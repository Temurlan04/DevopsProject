import { RoleGuard } from "@/components/shared/role-guard";
import { RoleSidebar } from "@/components/layout/role-sidebar";

const adminLinks = [
  { href: "/admin/dashboard", label: "Dashboard" },
  { href: "/admin/events", label: "Event Approvals" },
  { href: "/admin/users", label: "Users" },
  { href: "/admin/organizers", label: "Organizers" },
  { href: "/admin/bookings", label: "Bookings" },
  { href: "/admin/payments", label: "Payments" },
  { href: "/admin/refunds", label: "Refunds" },
  { href: "/admin/reports", label: "Reports" },
  { href: "/admin/audit-logs", label: "Audit Logs" },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <RoleGuard allowedRoles={["admin"]}>
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 flex flex-col md:flex-row gap-6">
        <RoleSidebar title="Admin Panel" links={adminLinks} />
        <div className="flex-1 min-w-0">{children}</div>
      </div>
    </RoleGuard>
  );
}
