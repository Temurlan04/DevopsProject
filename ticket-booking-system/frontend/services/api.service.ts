import { api } from "@/lib/axios";
import type { ApiResponse, AuditLog, Booking, EventItem, EventSeat, PaginatedData, Payment, Ticket, User, Venue } from "@/types";

export const authService = {
  async login(payload: { email: string; password: string }) {
    const { data } = await api.post<ApiResponse<{ user: User; access_token: string; refresh_token: string }>>("/auth/login", payload);
    return data.data;
  },
  async register(payload: { full_name: string; email: string; phone_number?: string; password: string; role?: string }) {
    const { data } = await api.post<ApiResponse<{ user: User; access_token: string; refresh_token: string }>>("/auth/register", payload);
    return data.data;
  },
  async me() {
    const { data } = await api.get<ApiResponse<User>>("/auth/me");
    return data.data;
  },
  async updateMe(payload: { full_name?: string; phone_number?: string }) {
    const { data } = await api.patch<ApiResponse<User>>("/auth/me", payload);
    return data.data;
  },
  async changePassword(payload: { current_password: string; new_password: string }) {
    const { data } = await api.post<ApiResponse<Record<string, never>>>("/auth/change-password", payload);
    return data;
  },
  async forgotPassword(email: string) {
    const { data } = await api.post<ApiResponse<{ reset_token_dev?: string }>>("/auth/forgot-password", { email });
    return data;
  },
  async resetPassword(payload: { token: string; new_password: string }) {
    const { data } = await api.post<ApiResponse<Record<string, never>>>("/auth/reset-password", payload);
    return data;
  },
  async logout(refresh_token: string | null) {
    await api.post("/auth/logout", refresh_token ? { refresh_token } : undefined).catch(() => {});
  },
};

export const eventService = {
  async list(params?: Record<string, string | number | boolean | undefined>) {
    const { data } = await api.get<ApiResponse<PaginatedData<EventItem>>>("/events", { params });
    return data.data;
  },
  async get(idOrSlug: string) {
    const { data } = await api.get<ApiResponse<EventItem>>(`/events/${idOrSlug}`);
    return data.data;
  },
  async create(payload: Record<string, unknown>) {
    const { data } = await api.post<ApiResponse<EventItem>>("/events", payload);
    return data.data;
  },
  async update(id: string, payload: Record<string, unknown>) {
    const { data } = await api.patch<ApiResponse<EventItem>>(`/events/${id}`, payload);
    return data.data;
  },
  async remove(id: string) {
    await api.delete(`/events/${id}`);
  },
  async publish(id: string) {
    const { data } = await api.post<ApiResponse<EventItem>>(`/events/${id}/publish`);
    return data.data;
  },
  async cancel(id: string) {
    const { data } = await api.post<ApiResponse<EventItem>>(`/events/${id}/cancel`);
    return data.data;
  },
  async approve(id: string) {
    const { data } = await api.post<ApiResponse<EventItem>>(`/events/${id}/approve`);
    return data.data;
  },
  async reject(id: string, reason: string) {
    const { data } = await api.post<ApiResponse<EventItem>>(`/events/${id}/reject`, { reason });
    return data.data;
  },
  async getSeats(idOrSlug: string) {
    const { data } = await api.get<ApiResponse<EventSeat[]>>(`/events/${idOrSlug}/seats`);
    return data.data;
  },
  async getEventBookings(id: string) {
    const { data } = await api.get<ApiResponse<Booking[]>>(`/events/${id}/bookings`);
    return data.data;
  },
};

export const venueService = {
  async list() {
    const { data } = await api.get<ApiResponse<PaginatedData<Venue>>>("/venues", { params: { page_size: 100 } });
    return data.data.items;
  },
  async get(id: string) {
    const { data } = await api.get<ApiResponse<Venue>>(`/venues/${id}`);
    return data.data;
  },
  async create(payload: Record<string, unknown>) {
    const { data } = await api.post<ApiResponse<Venue>>("/venues", payload);
    return data.data;
  },
  async getSeats(venueId: string) {
    const { data } = await api.get<ApiResponse<EventSeat[]>>(`/venues/${venueId}/seats`);
    return data.data;
  },
  async addSeats(venueId: string, seats: Record<string, unknown>[]) {
    const { data } = await api.post(`/venues/${venueId}/seats`, { seats });
    return data.data;
  },
  async toggleSeat(seatId: string, is_active: boolean) {
    const { data } = await api.patch(`/seats/${seatId}`, { is_active });
    return data.data;
  },
};

export const bookingService = {
  async create(payload: { event_id: string; seats: { seat_id: string; ticket_category_id?: string | null }[] }) {
    const { data } = await api.post<ApiResponse<Booking>>("/bookings", payload);
    return data.data;
  },
  async list() {
    const { data } = await api.get<ApiResponse<Booking[]>>("/bookings");
    return data.data;
  },
  async get(id: string) {
    const { data } = await api.get<ApiResponse<Booking>>(`/bookings/${id}`);
    return data.data;
  },
  async cancel(id: string) {
    const { data } = await api.post<ApiResponse<Booking>>(`/bookings/${id}/cancel`);
    return data.data;
  },
  async expire(id: string) {
    const { data } = await api.post<ApiResponse<Booking>>(`/bookings/${id}/expire`);
    return data.data;
  },
};

export const paymentService = {
  async create(booking_id: string) {
    const { data } = await api.post<ApiResponse<Payment>>("/payments", { booking_id, provider: "mock" });
    return data.data;
  },
  async mockComplete(paymentId: string, outcome: "successful" | "failed") {
    const { data } = await api.post<ApiResponse<{ payment: Payment }>>(`/payments/${paymentId}/mock-complete`, { outcome });
    return data.data;
  },
  async list() {
    const { data } = await api.get<ApiResponse<Payment[]>>("/payments");
    return data.data;
  },
  async refund(paymentId: string, reason = "Requested refund") {
    const { data } = await api.post<ApiResponse<Payment>>(`/payments/${paymentId}/refund`, { reason });
    return data.data;
  },
};

export const ticketService = {
  async list() {
    const { data } = await api.get<ApiResponse<Ticket[]>>("/tickets");
    return data.data;
  },
  async get(id: string) {
    const { data } = await api.get<ApiResponse<Ticket>>(`/tickets/${id}`);
    return data.data;
  },
  async downloadPdf(id: string, ticketNumber: string) {
    const res = await api.get(`/tickets/${id}/download`, { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `${ticketNumber}.pdf`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
  async validate(code: string, event_id?: string, mark_as_used = true) {
    const { data } = await api.post<ApiResponse<{ valid: boolean; reason: string; ticket: Ticket | null }>>("/tickets/validate", {
      code,
      event_id: event_id || null,
      mark_as_used,
    });
    return data.data;
  },
};

export const adminService = {
  async dashboard() {
    const { data } = await api.get<ApiResponse<Record<string, number>>>("/admin/dashboard");
    return data.data;
  },
  async users(role?: string) {
    const { data } = await api.get<ApiResponse<User[]>>("/admin/users", { params: role ? { role } : undefined });
    return data.data;
  },
  async updateUserStatus(userId: string, payload: { is_active?: boolean; role?: string }) {
    const { data } = await api.patch<ApiResponse<User>>(`/admin/users/${userId}/status`, payload);
    return data.data;
  },
  async events(status?: string) {
    const { data } = await api.get<ApiResponse<EventItem[]>>("/admin/events", { params: status ? { status } : undefined });
    return data.data;
  },
  async bookings() {
    const { data } = await api.get<ApiResponse<Booking[]>>("/admin/bookings");
    return data.data;
  },
  async payments(status?: string) {
    const { data } = await api.get<ApiResponse<Payment[]>>("/admin/payments", { params: status ? { status } : undefined });
    return data.data;
  },
  async reports() {
    const { data } = await api.get<ApiResponse<{ events: Array<{ event_id: string; event_title: string; category: string; status: string; confirmed_bookings: number; tickets_sold: number; revenue: number }>; total_revenue: number }>>("/admin/reports");
    return data.data;
  },
  async auditLogs() {
    const { data } = await api.get<ApiResponse<AuditLog[]>>("/admin/audit-logs");
    return data.data;
  },
};
