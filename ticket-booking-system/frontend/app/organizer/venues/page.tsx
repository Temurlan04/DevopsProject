"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { venueService } from "@/services/api.service";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

export default function VenuesPage() {
  const qc = useQueryClient();
  const { data: venues = [] } = useQuery({ queryKey: ["venues"], queryFn: venueService.list });
  const [name, setName] = useState("");
  const [address, setAddress] = useState("");
  const [city, setCity] = useState("");
  const [country, setCountry] = useState("");

  const createMut = useMutation({
    mutationFn: () => venueService.create({ name, address, city, country }),
    onSuccess: () => {
      toast.success("Venue created!");
      setName(""); setAddress(""); setCity(""); setCountry("");
      qc.invalidateQueries({ queryKey: ["venues"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Venue Management</h1>
      <Card>
        <CardHeader><CardTitle>Add Venue</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={(e) => { e.preventDefault(); createMut.mutate(); }} className="grid gap-3 sm:grid-cols-2">
            <Input required placeholder="Venue Name" value={name} onChange={(e) => setName(e.target.value)} />
            <Input required placeholder="Address" value={address} onChange={(e) => setAddress(e.target.value)} />
            <Input required placeholder="City" value={city} onChange={(e) => setCity(e.target.value)} />
            <Input required placeholder="Country" value={country} onChange={(e) => setCountry(e.target.value)} />
            <div className="sm:col-span-2"><Button type="submit" disabled={createMut.isPending}>Create Venue</Button></div>
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2">
        {venues.map((v) => (
          <Card key={v.id}>
            <CardContent className="p-5 flex items-center justify-between">
              <div>
                <h3 className="font-semibold">{v.name}</h3>
                <p className="text-xs text-muted-foreground">{v.address}, {v.city}, {v.country}</p>
                <p className="text-xs text-muted-foreground mt-1">Capacity: {v.capacity} seats</p>
              </div>
              <Link href={`/organizer/venues/${v.id}/seating`}>
                <Button size="sm" variant="outline">Edit Seating</Button>
              </Link>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
