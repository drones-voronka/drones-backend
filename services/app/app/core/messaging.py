import aio_pika

from app.core.config import settings


class Publisher:
    """ПУБЛИКАЦИЯ СООБЩЕНИЙ В RABBITMQ"""

    def __init__(self) -> None:
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None

    # Подключение
    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(settings.rabbitmq_url)
        self._channel = await self._connection.channel()

    # Публикация сообщения
    async def publish(self, routing_key: str, body: bytes) -> None:
        assert self._channel is not None, "Publisher не подключён"
        await self._channel.declare_queue(routing_key, durable=True)
        await self._channel.default_exchange.publish(
            aio_pika.Message(body, delivery_mode=aio_pika.DeliveryMode.PERSISTENT),
            routing_key=routing_key,
        )

    # Закрытие соединения
    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()


# Пример использования
publisher = Publisher()


class Consumer:
    """ПОТРЕБЛЕНИЕ СООБЩЕНИЙ ИЗ RABBITMQ"""

    def __init__(self) -> None:
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None

    # Подключение
    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(settings.rabbitmq_url)
        self._channel = await self._connection.channel()

    # Потребление очереди
    async def consume(self, queue_name: str, handler) -> None:
        assert self._channel is not None, "Consumer не подключён"
        queue = await self._channel.declare_queue(queue_name, durable=True)
        async with queue.iterator() as it:
            async for message in it:
                async with message.process():
                    await handler(message.body)

    # Закрытие соединения
    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()


# Пример использования
consumer = Consumer()
# await consumer.connect(); await consumer.consume("telemetry.solved", handler)
