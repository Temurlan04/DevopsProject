# Payment Integration Guide

Payment providers implement `app.services.payments.base.PaymentProvider`:

1. Subclass `PaymentProvider` (`create_payment`, `check_status`, `refund`, `verify_webhook_signature`).
2. Register your provider in `app/services/payments/factory.py` (`stripe`, `payme`, `click`, `uzum`, `paypal`).
3. Set `PAYMENT_PROVIDER` and `PAYMENT_SECRET_KEY` in `backend/.env`.
4. Point the provider webhook callback to `POST /api/v1/payments/webhook`. Webhooks are automatically deduplicated via `payment_webhook_events`.
