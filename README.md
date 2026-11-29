# Ticket Booking System — Microservices Architecture

Event ticket booking platform transformed into **6 independent FastAPI microservices** behind an **Nginx API Gateway**, communicating via **RabbitMQ** (event-driven Saga choreography) and isolated **Database-per-Service** PostgreSQL databases, with **Redis** distributed seat locks and a **Next.js 15** frontend.

## Services & Ports

| Service | Port | Owned Database | Responsibility |
| :--- | :--- | :--- | :--- |
| `gateway` (Nginx) | `8000` | — | Single API entry point (`/api/v1/*`) for the frontend |
| `auth-service` | `8001` | `auth_db` | Registration, login, JWT tokens, RBAC, admin user status |
| `catalog-service` | `8002` | `catalog_db` | Venues, seating layouts, events, ticket categories, uploads |
| `booking-service` | `8003` | `booking_db` + Redis | 10-min seat locks, double-booking prevention, expiration loop |
| `payment-service` | `8004` | `payment_db` | Payment providers (Mock/Stripe/Payme/Click/Uzum), webhooks, refunds |
| `ticket-service` | `8005` | `ticket_db` | Async QR ticket issuance, ReportLab PDFs, entry validation |
| `notification-service` | `8006` | `notification_db` | Email notifications, audit logs, Admin dashboard/report BFF |
| `frontend` (Next.js 15) | `3000` | — | Customer, Organizer, and Admin UI |
| `rabbitmq` | `5672` / `15672` | — | Topic exchange `ticket_events` + Management UI (`tbs_mq` / `tbs_mq_secret`) |

## Quick Start

```bash
docker compose up --build
```

- **Frontend:** http://localhost:3000
- **API Gateway:** http://localhost:8000/health
- **RabbitMQ Management UI:** http://localhost:15672 (`tbs_mq` / `tbs_mq_secret`)
- **Service Swagger UIs:**
  - Auth: http://localhost:8001/docs
  - Catalog: http://localhost:8002/docs
  - Booking: http://localhost:8003/docs
  - Payment: http://localhost:8004/docs
  - Ticket: http://localhost:8005/docs
  - Notification/Admin: http://localhost:8006/docs

## Demo Accounts (auto-seeded)

| Role | Email | Password |
| :--- | :--- | :--- |
| Customer | `customer@ticketbooking.local` | `Customer@12345` |
| Organizer | `organizer@ticketbooking.local` | `Organizer@12345` |
| Admin | `admin@ticketbooking.local` | `Admin@12345` |

## Event-Driven Checkout Saga

1. Customer reserves seats -> `booking-service` locks seats in Redis + `booking_db` (`uq_active_event_seat`).
2. Customer pays -> `payment-service` records payment, verifies webhook idempotently, and publishes `payment.succeeded` to RabbitMQ.
3. `booking-service` consumes `payment.succeeded` -> marks booking `confirmed`, releases Redis lock, and publishes `booking.confirmed` with seat/event snapshots.
4. `ticket-service` consumes `booking.confirmed` -> generates HMAC-signed QR tickets in `ticket_db` and publishes `tickets.issued`.
5. `notification-service` consumes domain events -> sends transactional emails and writes `audit_logs`.
6. On failure or refund -> `payment.failed` / `payment.refunded` automatically releases seats in `booking-service` and cancels/refunds tickets in `ticket-service`.

## Running Tests

```bash
make test
```

![CI Pipeline](https://github.com/Temurlan04/DevopsProject/actions/workflows/ci.yml/badge.svg)
