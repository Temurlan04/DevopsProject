import asyncio
from typing import Any, Dict

from app.services.email.service import email_service
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.email_tasks.send_email_task", autoretry_for=(Exception,), retry_kwargs={"max_retries": 3, "countdown": 10})
def send_email_task(to_email: str, subject: str, template_name: str, context: Dict[str, Any]) -> None:
    asyncio.run(email_service.send_template(to_email, subject, template_name, context))
