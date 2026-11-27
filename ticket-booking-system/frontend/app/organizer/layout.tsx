import { RoleGuard } from "@/components/shared/role-guard";
import { RoleSidebar } from "@/components/layout/role-sidebar";

const organizerLinks = [
  { href: "/organizer/dashboard", label: "Dashboard" },
  { href: "/organizer/events", label: "Manage Events" },
  { href: "/organizer/events/new", label: "Create Event" },
  { href: "/organizer/venues", label: "Venues & Seating" },
  { href: "/organizer/validate", label: "Ticket Validation" },
  { href: "/organizer/revenue", label: "Revenue" },
];

export default function OrganizerLayout({ children }: { children: React.ReactNode }) {
  return (
    <RoleGuard allowedRoles={["organizer", "admin"]}>
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 flex flex-col md:flex-row gap-6">
        <RoleSidebar title="Organizer" links={organizerLinks} />
        <div className="flex-1 min-w-0">{children}</div>
      </div>
    </RoleGuard>
  );
}
