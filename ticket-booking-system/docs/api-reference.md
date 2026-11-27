# API Reference

Base URL: `http://localhost:8000/api/v1` · Interactive Swagger UI: `http://localhost:8000/docs`.

## Response Envelope

Success:
```json
{ "success": true, "data": {}, "message": "Request completed successfully" }
```

Error:
```json
{ "success": false, "error": { "code": "VALIDATION_ERROR", "message": "Invalid request data", "details": {} } }
```

## Endpoints

- **Auth:** `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `PATCH /auth/me`, `POST /auth/change-password`, `POST /auth/forgot-password`, `POST /auth/reset-password`, `POST /auth/verify-email`
- **Events:** `GET /events`, `POST /events`, `GET /events/{id_or_slug}`, `PATCH /events/{id}`, `DELETE /events/{id}`, `POST /events/{id}/publish`, `POST /events/{id}/cancel`, `POST /events/{id}/approve`, `POST /events/{id}/reject`, `GET /events/{id}/seats`, `GET /events/{id}/ticket-categories`, `GET /events/{id}/bookings`, `GET /events/{id}/bookings/export`
- **Venues & Seats:** `GET /venues`, `POST /venues`, `GET /venues/{id}`, `PATCH /venues/{id}`, `DELETE /venues/{id}`, `GET /venues/{id}/seats`, `POST /venues/{id}/seats`, `PATCH /seats/{id}`, `DELETE /seats/{id}`
- **Bookings:** `POST /bookings`, `GET /bookings`, `GET /bookings/{id}`, `POST /bookings/{id}/cancel`, `POST /bookings/{id}/expire`
- **Payments:** `POST /payments`, `GET /payments/{id}`, `POST /payments/webhook`, `POST /payments/{id}/mock-complete`, `POST /payments/{id}/refund`
- **Tickets:** `GET /tickets`, `GET /tickets/{id}`, `GET /tickets/{id}/download`, `POST /tickets/validate`, `POST /tickets/{id}/use`
- **Admin:** `GET /admin/dashboard`, `GET /admin/users`, `PATCH /admin/users/{id}/status`, `GET /admin/events`, `GET /admin/bookings`, `GET /admin/payments`, `GET /admin/reports`, `GET /admin/audit-logs`
