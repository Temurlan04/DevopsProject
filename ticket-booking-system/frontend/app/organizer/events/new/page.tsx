"use client";

import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { z } from "zod";
import { eventFormSchema } from "@/validations/schemas";
import { eventService, venueService } from "@/services/api.service";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

type FormValues = z.infer<typeof eventFormSchema>;

export default function CreateEventPage() {
  const router = useRouter();
  const { data: venues = [] } = useQuery({ queryKey: ["venues"], queryFn: venueService.list });
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(eventFormSchema),
    defaultValues: { category: "Concert", language: "English", standard_price: 50, vip_price: 120 },
  });

  const onSubmit = async (v: FormValues) => {
    try {
      const startIso = new Date(v.start_datetime).toISOString();
      const endIso = new Date(v.end_datetime).toISOString();
      const nowIso = new Date().toISOString();
      const created = await eventService.create({
        title: v.title,
        category: v.category,
        venue_id: v.venue_id,
        description: v.description,
        image_url: v.image_url || undefined,
        start_datetime: startIso,
        end_datetime: endIso,
        language: v.language,
        age_limit: v.age_limit || undefined,
        terms_and_conditions: v.terms_and_conditions || undefined,
        ticket_categories: [
          { name: "Standard", seat_type: "standard", price: v.standard_price, currency: "USD", quantity: 100, sale_start: nowIso, sale_end: startIso },
          { name: "VIP", seat_type: "vip", price: v.vip_price, currency: "USD", quantity: 20, sale_start: nowIso, sale_end: startIso },
        ],
      });
      await eventService.publish(created.id);
      toast.success("Event created and published!");
      router.push("/organizer/events");
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to create event"));
    }
  };

  return (
    <Card>
      <CardHeader><CardTitle>Create New Event</CardTitle></CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="text-sm font-medium">Event Title</label>
              <Input {...register("title")} placeholder="Summer Live Concert" />
              {errors.title && <p className="text-xs text-destructive">{errors.title.message}</p>}
            </div>
            <div>
              <label className="text-sm font-medium">Category</label>
              <Input {...register("category")} placeholder="Concert" />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="text-sm font-medium">Venue</label>
              <select {...register("venue_id")} className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
                <option value="">Select venue...</option>
                {venues.map((vn) => <option key={vn.id} value={vn.id}>{vn.name} ({vn.city})</option>)}
              </select>
              {errors.venue_id && <p className="text-xs text-destructive">{errors.venue_id.message}</p>}
            </div>
            <div>
              <label className="text-sm font-medium">Image URL (optional)</label>
              <Input {...register("image_url")} placeholder="https://..." />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="text-sm font-medium">Start Date & Time</label>
              <Input type="datetime-local" {...register("start_datetime")} />
            </div>
            <div>
              <label className="text-sm font-medium">End Date & Time</label>
              <Input type="datetime-local" {...register("end_datetime")} />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div><label className="text-sm font-medium">Standard Price (USD)</label><Input type="number" step="0.01" {...register("standard_price")} /></div>
            <div><label className="text-sm font-medium">VIP Price (USD)</label><Input type="number" step="0.01" {...register("vip_price")} /></div>
            <div><label className="text-sm font-medium">Language</label><Input {...register("language")} /></div>
          </div>

          <div>
            <label className="text-sm font-medium">Description</label>
            <textarea rows={4} {...register("description")} className="w-full rounded-md border border-input bg-background p-3 text-sm" placeholder="Describe the event..." />
            {errors.description && <p className="text-xs text-destructive">{errors.description.message}</p>}
          </div>

          <Button type="submit" disabled={isSubmitting}>{isSubmitting ? "Creating..." : "Create & Publish Event"}</Button>
        </form>
      </CardContent>
    </Card>
  );
}
