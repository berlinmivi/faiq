import logging
import asyncio
import json
from datetime import datetime, timezone
from logging.handlers import QueueHandler, QueueListener
from queue import Queue

import asyncpg
import logging_loki

from app.config import get_settings

settings = get_settings()


class AsyncPostgresHandler(logging.Handler):
    def __init__(self, pool: asyncpg.Pool):
        super().__init__()
        self._pool = pool
        self._loop = asyncio.get_event_loop()

    def emit(self, record: logging.LogRecord) -> None:
        self._loop.call_soon_threadsafe(
            asyncio.ensure_future,
            self._insert(record)
        )
    
    async def _insert(self, record: logging.LogRecord) -> None:
        extra = {
            k: v for k, v in record.__dict__.items()
            if k not in {
                "msg", "args", "levelname", "levelno", "pathname",
                "filename", "module", "exc_info", "exc_text", "stack_info",
                "lineno", "funcName", "created", "msecs", "relativeCreated",
                "thread", "threadName", "processName", "process", "name",
                "message", "asctime"
            }
        }
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO logs (timestamp, level, logger, message, module, func_name, request_id, extra)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    """,
                    datetime.now(timezone.utc),
                    record.levelname,
                    record.name,
                    record.getMessage(),
                    record.module,
                    record.funcName,
                    extra.pop("request_id", None),
                    json.dumps(extra),
                )
        except Exception:
            self.handleError(record)

def _build_loki_handler() -> logging_loki.LokiQueueHandler:
    return logging_loki.LokiQueueHandler(
        Queue(-1),
        url=settings.loki_url,
        tags={"app": "interview-api", "env": settings.app_env},
        version="1",
    )

def setup_logger(pool: asyncpg.Pool) -> None:
    root = logging.getLogger()
    root.setLevel(logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    pg_handler = AsyncPostgresHandler(pool)
    loki_handler = _build_loki_handler()

    queue: Queue = Queue(-1)
    queue_handler = QueueHandler(queue)
    listener = QueueListener(queue, pg_handler, loki_handler, respect_handler_level=True)
    listener.start()

    root.addHandler(console_handler)
    root.addHandler(queue_handler)

    logging.getLogger("uvicorn.access").propagate = False
    logging.getLogger("asyncpg").setLevel(logging.WARNING)