"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

export interface SidebarLink {
  href: string;
  label: string;
}

export function RoleSidebar({ title, links }: { title: string; links: SidebarLink[] }) {
  const pathname = usePathname();
  return (
    <aside className="w-full md:w-60 shrink-0">
      <div className="rounded-xl border border-border bg-card p-4">
        <h2 className="px-3 pb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">{title}</h2>
        <nav className="flex md:flex-col gap-1 overflow-x-auto">
          {links.map((item) => {
            const active = pathname === item.href || pathname?.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "rounded-lg px-3 py-2 text-sm font-medium whitespace-nowrap transition-colors",
                  active
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                )}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </aside>
  );
}
