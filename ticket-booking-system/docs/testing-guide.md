# Testing Guide

## Backend (Pytest)
```bash
cd backend
pytest -v
```
Tests run against an in-memory async SQLite database + FakeRedis so they execute in seconds without external dependencies. Covers auth, RBAC, events, seat availability, concurrent double-booking prevention, expiration, payments, webhook idempotency, PDF tickets, duplicate scan rejection, and refunds.

## Frontend (Playwright)
```bash
cd frontend
npx playwright install
npx playwright test
```
