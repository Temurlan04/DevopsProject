import logging
from email.message import EmailMessage

import aiosmtplib

from app.core.config import settings
from app.services.email.base import EmailProvider

logger = logging.getLogger(__name__)


class ConsoleEmailProvider(EmailProvider):
    async def send(self, to_email: str, subject: str, html_body: str) -> None:
        logger.info(f"[EMAIL-DEV] To: {to_email} | Subject: {subject}")


class SMTPEmailProvider(EmailProvider):
    async def send(self, to_email: str, subject: str, html_body: str) -> None:
        msg = EmailMessage()
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content("Please view this message in an HTML-capable email client.")
        msg.add_alternative(html_body, subtype="html")
        try:
            await aiosmtplib.send(
                msg,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USERNAME or None,
                password=settings.SMTP_PASSWORD or None,
                start_tls=settings.SMTP_USE_TLS,
            )
        except Exception as exc:
            logger.warning(f"SMTP send failed ({exc}); logged email to {to_email}: {subject}")
