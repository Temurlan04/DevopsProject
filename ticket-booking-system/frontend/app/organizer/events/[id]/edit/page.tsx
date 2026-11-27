"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { eventService } from "@/services/api.service";
import { extractErrorMessage } from "@/lib/axios";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

export default function EditEventPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { data: event } = useQuery({ queryKey: ["event", params.id], queryFn: () => eventService.get(params.id) });

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("");
  const [description, setDescription] = useState("");
  const [imageUrl, setImageUrl] = useState("");

  useEffect(() => {
    if (event) {
      setTitle(event.title);
      setCategory(event.category);
      setDescription(event.description);
      setImageUrl(event.image_url || "");
    }
  }, [event]);

  const onSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await eventService.update(params.id, { title, category, description, image_url: imageUrl || undefined });
      toast.success("Event updated!");
      router.push("/organizer/events");
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  return (
    <Card>
      <CardHeader><CardTitle>Edit Event</CardTitle></CardHeader>
      <CardContent>
        <form onSubmit={onSave} className="space-y-4">
          <div><label className="text-sm font-medium">Title</label><Input value={title} onChange={(e) => setTitle(e.target.value)} required /></div>
          <div><label className="text-sm font-medium">Category</label><Input value={category} onChange={(e) => setCategory(e.target.value)} required /></div>
          <div><label className="text-sm font-medium">Image URL</label><Input value={imageUrl} onChange={(e) => setImageUrl(e.target.value)} /></div>
          <div><label className="text-sm font-medium">Description</label><textarea rows={4} value={description} onChange={(e) => setDescription(e.target.value)} className="w-full rounded-md border border-input bg-background p-3 text-sm" required /></div>
          <Button type="submit">Save Changes</Button>
        </form>
      </CardContent>
    </Card>
  );
}
