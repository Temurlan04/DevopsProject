import asyncio
import json
import logging
import os
from typing import Any, Awaitable, Callable, Dict, Optional

import aio_pika

logger = logging.getLogger("shared.messaging")
EXCHANGE_NAME = "ticket_events"


class EventBus:
    """Lightweight async RabbitMQ Topic Exchange publisher & consumer."""

    def __init__(self, url: Optional[str] = None) -> None:
        self.url = url or os.getenv("RABBITMQ_URL", "")
        self._connection: Optional[aio_pika.abc.AbstractRobustConnection] = None
        self._channel: Optional[aio_pika.abc.AbstractChannel] = None
        self._exchange: Optional[aio_pika.abc.AbstractExchange] = None

    async def connect(self, retries: int = 10, delay: float = 2.0) -> bool:
        if not self.url:
            logger.info("RABBITMQ_URL not set; running EventBus in no-op mode.")
            return False
        for attempt in range(1, retries + 1):
            try:
                self._connection = await aio_pika.connect_robust(self.url)
                self._channel = await self._connection.channel()
                await self._channel.set_qos(prefetch_count=10)
                self._exchange = await self._channel.declare_exchange(
                    EXCHANGE_NAME, aio_pika.ExchangeType.TOPIC, durable=True
                )
                logger.info("Connected to RabbitMQ exchange '%s'", EXCHANGE_NAME)
                return True
            except Exception as exc:
                logger.warning("RabbitMQ connect attempt %d/%d failed: %s", attempt, retries, exc)
                await asyncio.sleep(delay)
        return False

    async def publish(self, routing_key: str, payload: Dict[str, Any]) -> None:
        if not self._exchange:
            logger.debug("EventBus offline; skipped publish %s", routing_key)
            return
        body = json.dumps(payload, default=str).encode("utf-8")
        message = aio_pika.Message(
            body=body,
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        )
        await self._exchange.publish(message, routing_key=routing_key)
        logger.info("Published event [%s]", routing_key)

    async def subscribe(
        self,
        queue_name: str,
        routing_keys: list[str],
        handler: Callable[[str, Dict[str, Any]], Awaitable[None]],
    ) -> None:
        if not self._channel or not self._exchange:
            return
        queue = await self._channel.declare_queue(queue_name, durable=True)
        for key in routing_keys:
            await queue.bind(self._exchange, routing_key=key)

        async def _on_message(msg: aio_pika.abc.AbstractIncomingMessage) -> None:
            async with msg.process(requeue=False):
                try:
                    data = json.loads(msg.body.decode("utf-8"))
                    await handler(msg.routing_key or "", data)
                except Exception as exc:
                    logger.exception("Error processing event [%s]: %s", msg.routing_key, exc)

        await queue.consume(_on_message)
        logger.info("Subscribed queue '%s' to %s", queue_name, routing_keys)

    async def close(self) -> None:
        if self._connection and not self._connection.is_closed:
            await self._connection.close()
