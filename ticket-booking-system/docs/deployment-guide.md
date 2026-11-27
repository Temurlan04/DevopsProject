# Deployment Guide

1. Set strong production values for `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, `TICKET_SIGNING_SECRET`, `PAYMENT_SECRET_KEY`, and PostgreSQL credentials.
2. Set `ENVIRONMENT=production` and `DEBUG=false`.
3. Configure `EMAIL_PROVIDER=smtp` with your SMTP/SendGrid/Amazon SES credentials.
4. Build and run behind Nginx/Caddy with TLS termination, or deploy containers on ECS/Kubernetes.
