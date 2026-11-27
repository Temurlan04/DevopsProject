# Database Schema

All tables use UUID primary keys, `created_at`/`updated_at` timestamps, and foreign-key constraints.

- `users`, `refresh_tokens`, `auth_action_tokens`
- `venues`, `seats` (unique `(venue_id, section, row_name, seat_number)`)
- `events` (indexed on `slug`, `start_datetime`, `status`), `ticket_categories`
- `bookings` (indexed on `user_id`, `event_id`, `booking_reference`, `status`)
- `booking_items` with partial unique index `uq_active_event_seat ON (event_id, seat_id) WHERE is_active_reservation = true` preventing double-booking at the database level
- `payments` (indexed on `transaction_id`), `payment_webhook_events` (unique `(provider, external_event_id)` for idempotency)
- `tickets` (indexed on `ticket_number`, `status`)
- `audit_logs`
