export type UserRole = "customer" | "organizer" | "admin";

export interface ApiResponse<T> {
  success: boolean;
  data: T;
  message: string;
}

export interface PaginatedData<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface User {
  id: string;
  full_name: string;
  email: string;
  phone_number?: string | null;
  role: UserRole;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
  updated_at: string;
}

export interface Venue {
  id: string;
  name: string;
  address: string;
  city: string;
  country: string;
  latitude?: number | null;
  longitude?: number | null;
  capacity: number;
  description?: string | null;
  image_url?: string | null;
}

export interface TicketCategory {
  id: string;
  event_id: string;
  name: string;
  description?: string | null;
  seat_type: "standard" | "vip" | "premium" | "disabled" | "standing";
  price: number;
  currency: string;
  quantity: number;
  sale_start: string;
  sale_end: string;
  is_active: boolean;
}

export interface EventItem {
  id: string;
  organizer_id: string;
  venue_id: string;
  title: string;
  slug: string;
  description: string;
  category: string;
  image_url?: string | null;
  start_datetime: string;
  end_datetime: string;
  status: "draft" | "pending_approval" | "published" | "cancelled" | "completed" | "rejected";
  age_limit?: number | null;
  language: string;
  terms_and_conditions?: string | null;
  rejection_reason?: string | null;
  venue?: Venue | null;
  ticket_categories: TicketCategory[];
  min_price?: number | null;
  available_seats_count?: number | null;
}

export interface EventSeat {
  id: string;
  venue_id: string;
  section: string;
  row_name: string;
  seat_number: string;
  seat_type: "standard" | "vip" | "premium" | "disabled" | "standing";
  position_x: number;
  position_y: number;
  is_active: boolean;
  status: "available" | "reserved" | "sold" | "disabled";
  ticket_category_id?: string | null;
  price?: number | null;
  currency: string;
}

export interface BookingItem {
  id: string;
  seat_id: string;
  ticket_category_id: string;
  price: number;
  ticket_code: string;
  section?: string | null;
  row_name?: string | null;
  seat_number?: string | null;
  category_name?: string | null;
}

export interface Booking {
  id: string;
  user_id: string;
  event_id: string;
  booking_reference: string;
  status: "pending" | "confirmed" | "expired" | "cancelled" | "refunded" | "partially_refunded";
  subtotal: number;
  discount_amount: number;
  service_fee: number;
  total_amount: number;
  currency: string;
  expires_at: string;
  confirmed_at?: string | null;
  cancelled_at?: string | null;
  created_at: string;
  event_title?: string | null;
  event_start_datetime?: string | null;
  venue_name?: string | null;
  items: BookingItem[];
}

export interface Payment {
  id: string;
  booking_id: string;
  user_id: string;
  provider: string;
  transaction_id: string;
  amount: number;
  currency: string;
  status: "pending" | "processing" | "successful" | "failed" | "cancelled" | "refunded";
  payment_url?: string | null;
  paid_at?: string | null;
  refunded_at?: string | null;
  created_at: string;
}

export interface Ticket {
  id: string;
  booking_id: string;
  event_id: string;
  ticket_number: string;
  qr_code: string;
  qr_image_base64?: string | null;
  status: "valid" | "used" | "cancelled" | "refunded";
  issued_at: string;
  used_at?: string | null;
  event_title?: string | null;
  event_start_datetime?: string | null;
  venue_name?: string | null;
  venue_address?: string | null;
  section?: string | null;
  row_name?: string | null;
  seat_number?: string | null;
  category_name?: string | null;
  price?: number | null;
  currency: string;
  booking_reference?: string | null;
  holder_name?: string | null;
}

export interface AuditLog {
  id: string;
  actor_id?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  details: Record<string, unknown>;
  ip_address?: string | null;
  created_at: string;
}
