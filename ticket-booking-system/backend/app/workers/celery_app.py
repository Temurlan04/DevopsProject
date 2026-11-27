from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "ticket_booking_system",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks.booking_tasks", "app.workers.tasks.email_tasks"],
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "expire-pending-bookings-every-minute": {
            "task": "app.workers.tasks.booking_tasks.expire_pending_bookings_task",
            "schedule": 60.0,
        },
    },
)
