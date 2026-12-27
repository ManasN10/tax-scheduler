"""Live updates. Postgres announces each committed change, and browsers get its topic.

An event says only which data went stale: queue, booking or schedule. The browser refetches,
so a dropped event stream costs nothing once it reconnects.
"""

import asyncio
import logging
from collections.abc import AsyncIterator

import psycopg

from app.config import settings

log = logging.getLogger(__name__)


class Hub:
    def __init__(self) -> None:
        self.listeners: set[asyncio.Queue[str]] = set()

    async def listen(self) -> None:
        """Runs for the life of the server and reconnects if the database goes away."""
        url = settings().database_url.replace("postgresql+psycopg", "postgresql")
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(url, autocommit=True) as c:
                    await c.execute("LISTEN clinic")
                    # Anything may have changed while nobody was listening.
                    for topic in ("queue", "booking", "schedule"):
                        self.tell(topic)
                    async for note in c.notifies():
                        self.tell(note.payload)
            except psycopg.OperationalError:
                log.warning("Lost the database event stream. Reconnecting.")
                await asyncio.sleep(1)

    def tell(self, topic: str) -> None:
        for listener in self.listeners:
            listener.put_nowait(topic)

    async def stream(self) -> AsyncIterator[str]:
        listener: asyncio.Queue[str] = asyncio.Queue()
        self.listeners.add(listener)
        try:
            yield "retry: 1000\nevent: ready\ndata: {}\n\n"
            while True:
                try:
                    topic = await asyncio.wait_for(listener.get(), 15)
                    yield f"event: {topic}\ndata: {{}}\n\n"
                except TimeoutError:
                    yield ": still here\n\n"
        finally:
            self.listeners.discard(listener)


hub = Hub()
