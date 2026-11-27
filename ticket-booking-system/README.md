# Ticket Booking System

Production-ready full-stack event ticket booking platform built with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.0**, **Redis**, **Celery**, **Next.js 15**, **TypeScript**, and **Tailwind CSS**.

## Quick Start

```bash
docker compose up --build
```

- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000/api/v1
- **Swagger Docs:** http://localhost:8000/docs

## Demo Accounts (auto-seeded on startup)

| Role | Email | Password |
| :--- | :--- | :--- |
| Admin | `admin@ticketbooking.local` | `Admin@12345` |
| Organizer | `organizer@ticketbooking.local` | `Organizer@12345` |
| Customer | `customer@ticketbooking.local` | `Customer@12345` |

## Useful Commands

```bash
# Run Alembic database migrations
docker compose exec backend alembic upgrade head

# Run database seed script
docker compose exec backend python -m app.db.seed

# Run backend Pytest test suite
docker compose exec backend pytest -v

# Run frontend Playwright E2E tests
docker compose exec frontend npx playwright test
```

## Documentation

- [API Reference](docs/api-reference.md)
- [Database Schema](docs/database-schema.md)
- [Payment Integration Guide](docs/payment-integration-guide.md)
- [Deployment Guide](docs/deployment-guide.md)
- [Testing Guide](docs/testing-guide.md)
