import * as React from "react";
import { cn } from "@/lib/utils";

const variantStyles: Record<string, string> = {
  default: "bg-primary/10 text-primary border-primary/20",
  success: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border-emerald-500/20",
  warning: "bg-amber-500/15 text-amber-700 dark:text-amber-400 border-amber-500/20",
  danger: "bg-red-500/15 text-red-700 dark:text-red-400 border-red-500/20",
  secondary: "bg-secondary text-secondary-foreground border-border",
};

export function Badge({
  children,
  variant = "default",
  className,
}: {
  children: React.ReactNode;
  variant?: keyof typeof variantStyles;
  className?: string;
}) {
  return (
    <span className={cn("inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize", variantStyles[variant] || variantStyles.default, className)}>
      {children}
    </span>
  );
}
