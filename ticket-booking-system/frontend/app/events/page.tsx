"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { eventService } from "@/services/api.service";
import { EventCard } from "@/features/events/event-card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

export default function EventsListingPage() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [city, setCity] = useState("");
  const [sortBy, setSortBy] = useState<"date" | "price" | "popularity">("date");
  const [page, setPage] = useState(1);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["events", search, category, city, sortBy, page],
    queryFn: () =>
      eventService.list({
        search: search || undefined,
        category: category || undefined,
        city: city || undefined,
        sort_by: sortBy,
        page,
        page_size: 9,
      }),
  });

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <div>
        <h1 className="text-3xl font-bold">Explore Events</h1>
        <p className="text-muted-foreground mt-1">Search by title, filter by category or city, and sort by date, price, or popularity.</p>
      </div>

      {/* Filters */}
      <div className="grid gap-3 rounded-xl border border-border bg-card p-4 md:grid-cols-5">
        <div className="relative md:col-span-2">
          <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search events..."
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            className="pl-9"
          />
        </div>
        <select
          value={category}
          onChange={(e) => { setCategory(e.target.value); setPage(1); }}
          className="h-10 rounded-md border border-input bg-background px-3 text-sm"
        >
          <option value="">All Categories</option>
          <option value="Concert">Concert</option>
          <option value="Conference">Conference</option>
          <option value="Music">Music</option>
          <option value="Sports">Sports</option>
          <option value="Theater">Theater</option>
        </select>
        <Input
          placeholder="City (e.g. Tashkent)"
          value={city}
          onChange={(e) => { setCity(e.target.value); setPage(1); }}
        />
        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value as "date" | "price" | "popularity")}
          className="h-10 rounded-md border border-input bg-background px-3 text-sm"
        >
          <option value="date">Sort: Upcoming Date</option>
          <option value="price">Sort: Lowest Price</option>
          <option value="popularity">Sort: Popularity</option>
        </select>
      </div>

      {isLoading ? (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((i) => <Skeleton key={i} className="h-80 rounded-xl" />)}
        </div>
      ) : isError ? (
        <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-8 text-center text-sm text-destructive">
          Failed to load events. Please check that the backend is running.
        </div>
      ) : data?.items.length ? (
        <>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((ev) => <EventCard key={ev.id} event={ev} />)}
          </div>
          {data.total_pages > 1 && (
            <div className="flex items-center justify-center gap-2 pt-4">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
              <span className="text-sm text-muted-foreground">Page {data.page} of {data.total_pages}</span>
              <Button variant="outline" size="sm" disabled={page >= data.total_pages} onClick={() => setPage((p) => p + 1)}>Next</Button>
            </div>
          )}
        </>
      ) : (
        <div className="rounded-xl border border-dashed border-border p-12 text-center text-muted-foreground">
          No events match your search criteria.
        </div>
      )}
    </div>
  );
}
