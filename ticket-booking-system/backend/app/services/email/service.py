from pathlib import Path
from typing import Any, Dict

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import settings
from app.services.email.base import EmailProvider
from app.services.email.smtp_provider import ConsoleEmailProvider, SMTPEmailProvider

TEMPLATES_DIR = Path(__file__).parent / "templates"
jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)


def get_email_provider() -> EmailProvider:
    if settings.EMAIL_PROVIDER.lower() == "smtp":
        return SMTPEmailProvider()
    return ConsoleEmailProvider()


class EmailService:
    def __init__(self, provider: EmailProvider | None = None) -> None:
        self.provider = provider or get_email_provider()

    async def send_template(self, to_email: str, subject: str, template_name: str, context: Dict[str, Any]) -> None:
        template = jinja_env.get_template(template_name)
        html = template.render(app_name=settings.APP_NAME, frontend_url=settings.FRONTEND_URL, **context)
        await self.provider.send(to_email, subject, html)


email_service = EmailService()
