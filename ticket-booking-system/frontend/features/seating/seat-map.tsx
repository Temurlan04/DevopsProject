"use client";

import type { EventSeat } from "@/types";
import { cn, formatCurrency } from "@/lib/utils";

interface SeatMapProps {
  seats: EventSeat[];
  selectedIds: string[];
  onToggleSeat: (seat: EventSeat) => void;
}

export function SeatMap({ seats, selectedIds, onToggleSeat }: SeatMapProps) {
  // Group seats by row_name preserving vertical order
  const rowsMap = new Map<string, { section: string; seats: EventSeat[] }>();
  for (const seat of seats) {
    const key = `${seat.section}__${seat.row_name}`;
    if (!rowsMap.has(key)) {
      rowsMap.set(key, { section: seat.section, seats: [] });
    }
    rowsMap.get(key)!.seats.push(seat);
  }

  const rows = Array.from(rowsMap.entries()).map(([key, value]) => ({
    key,
    rowName: value.seats[0]?.row_name || "",
    section: value.section,
    seats: value.seats.sort((a, b) => Number(a.seat_number) - Number(b.seat_number)),
  }));

  return (
    <div className="space-y-6">
      {/* Legend */}
      <div className="flex flex-wrap items-center justify-center gap-4 rounded-lg border border-border bg-muted/30 p-3 text-xs font-medium">
        <span className="flex items-center gap-1.5"><span className="h-3.5 w-3.5 rounded bg-emerald-500 inline-block" /> Available</span>
        <span className="flex items-center gap-1.5"><span className="h-3.5 w-3.5 rounded bg-blue-600 inline-block" /> Selected</span>
        <span className="flex items-center gap-1.5"><span className="h-3.5 w-3.5 rounded bg-amber-400 inline-block" /> Temporarily Reserved</span>
        <span className="flex items-center gap-1.5"><span className="h-3.5 w-3.5 rounded bg-red-500 inline-block" /> Sold</span>
        <span className="flex items-center gap-1.5"><span className="h-3.5 w-3.5 rounded bg-slate-400 inline-block" /> Disabled</span>
      </div>

      {/* Stage */}
      <div className="mx-auto max-w-xl rounded-t-3xl bg-slate-800 dark:bg-slate-700 py-2.5 text-center text-xs font-semibold uppercase tracking-widest text-white shadow">
        Stage / Screen
      </div>

      {/* Interactive Rows */}
      <div className="overflow-x-auto pb-2">
        <div className="min-w-[560px] space-y-3">
          {rows.map((row) => (
            <div key={row.key} className="flex items-center justify-center gap-3">
              <div className="w-28 text-right text-xs text-muted-foreground truncate" title={row.section}>
                <span className="font-semibold text-foreground">Row {row.rowName}</span>
                <div className="text-[10px]">{row.section}</div>
              </div>
              <div className="flex items-center gap-1.5">
                {row.seats.map((seat) => {
                  const isSelected = selectedIds.includes(seat.id);
                  const isAvailable = seat.status === "available";
                  let colorClass = "bg-slate-400 text-white cursor-not-allowed opacity-70";
                  if (isSelected) {
                    colorClass = "bg-blue-600 text-white ring-2 ring-blue-300 scale-105 cursor-pointer";
                  } else if (seat.status === "available") {
                    colorClass = "bg-emerald-500 hover:bg-emerald-600 text-white cursor-pointer";
                  } else if (seat.status === "reserved") {
                    colorClass = "bg-amber-400 text-slate-950 cursor-not-allowed";
                  } else if (seat.status === "sold") {
                    colorClass = "bg-red-500 text-white cursor-not-allowed";
                  }

                  return (
                    <button
                      key={seat.id}
                      type="button"
                      disabled={!isAvailable && !isSelected}
                      onClick={() => onToggleSeat(seat)}
                      title={`${seat.section} · Row ${seat.row_name}, Seat ${seat.seat_number} (${seat.seat_type.toUpperCase()}) - ${formatCurrency(seat.price, seat.currency)} [${seat.status}]`}
                      aria-label={`Row ${seat.row_name} Seat ${seat.seat_number} ${seat.status}`}
                      className={cn(
                        "flex h-9 w-9 items-center justify-center rounded-md text-xs font-semibold transition-all",
                        colorClass
                      )}
                    >
                      {seat.seat_number}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
