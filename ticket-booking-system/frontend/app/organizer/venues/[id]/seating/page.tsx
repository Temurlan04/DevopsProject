"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { venueService } from "@/services/api.service";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

export default function SeatingLayoutEditorPage() {
  const params = useParams<{ id: string }>();
  const qc = useQueryClient();
  const { data: venue } = useQuery({ queryKey: ["venue", params.id], queryFn: () => venueService.get(params.id) });
  const { data: seats = [] } = useQuery({ queryKey: ["venue-seats", params.id], queryFn: () => venueService.getSeats(params.id) });

  const [section, setSection] = useState("Main Hall");
  const [rowName, setRowName] = useState("G");
  const [count, setCount] = useState(10);
  const [seatType, setSeatType] = useState("standard");

  const addRowMut = useMutation({
    mutationFn: () => {
      const payload = Array.from({ length: count }, (_, idx) => ({
        section,
        row_name: rowName,
        seat_number: String(idx + 1),
        seat_type: seatType,
        position_x: (idx + 1) * 56,
        position_y: 400,
        is_active: true,
      }));
      return venueService.addSeats(params.id, payload);
    },
    onSuccess: () => {
      toast.success(`Added Row ${rowName} (${count} seats)!`);
      qc.invalidateQueries({ queryKey: ["venue-seats", params.id] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const toggleMut = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => venueService.toggleSeat(id, active),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["venue-seats", params.id] }),
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Seating Layout Editor — {venue?.name}</h1>
      <Card>
        <CardHeader><CardTitle>Bulk Add Row</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={(e) => { e.preventDefault(); addRowMut.mutate(); }} className="grid gap-3 sm:grid-cols-5">
            <Input value={section} onChange={(e) => setSection(e.target.value)} placeholder="Section" required />
            <Input value={rowName} onChange={(e) => setRowName(e.target.value)} placeholder="Row (e.g. G)" required />
            <Input type="number" min={1} max={30} value={count} onChange={(e) => setCount(Number(e.target.value))} />
            <select value={seatType} onChange={(e) => setSeatType(e.target.value)} className="h-10 rounded-md border border-input bg-background px-2 text-sm">
              <option value="standard">Standard</option>
              <option value="premium">Premium</option>
              <option value="vip">VIP</option>
              <option value="disabled">Accessible</option>
              <option value="standing">Standing</option>
            </select>
            <Button type="submit" disabled={addRowMut.isPending}>Add Row</Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Configured Seats ({seats.length}) — Click a seat to enable/disable</CardTitle></CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {seats.map((s) => (
            <button
              key={s.id}
              onClick={() => toggleMut.mutate({ id: s.id, active: !s.is_active })}
              className={`rounded-md px-2.5 py-1.5 text-xs font-medium border ${
                s.is_active ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-700 dark:text-emerald-300" : "bg-muted text-muted-foreground line-through"
              }`}
            >
              {s.row_name}-{s.seat_number} ({s.seat_type})
            </button>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
