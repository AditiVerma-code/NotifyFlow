from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

import redis

from app.config import settings
from app.logging_config import get_logger
from app.models import Reminder

logger = get_logger("notifyflow.queue_bridge")


class QueueBridge:
    """Publishes scheduled reminder descriptors to Redis for the BullMQ worker pool."""

    def __init__(self, redis_url: str = "") -> None:
        self.redis_url = redis_url
        self._in_memory_events: list[dict] = []

    def enqueue_reminder(self, reminder: Reminder) -> str:
        job_id = f"nf_rem_{reminder.id}_{uuid.uuid4().hex[:8]}"
        delay_ms = 0
        if reminder.run_at is not None:
            now = datetime.now(timezone.utc)
            run_at = (
                reminder.run_at
                if reminder.run_at.tzinfo is not None
                else reminder.run_at.replace(tzinfo=timezone.utc)
            )
            delay_ms = max(0, int((run_at - now).total_seconds() * 1000))

        message = {
            "bull_job_id": job_id,
            "reminder_id": reminder.id,
            "channel": reminder.channel,
            "recipient": reminder.recipient,
            "payload": reminder.payload_json,
            "schedule_type": reminder.schedule_type,
            "delay_ms": delay_ms,
            "cron_expression": reminder.cron_expression,
            "max_attempts": reminder.max_attempts,
        }

        if self.redis_url:
            try:
                client = redis.from_url(self.redis_url)
                client.lpush("notifyflow:dispatch", json.dumps(message))
                logger.info("Published job to Redis dispatch channel", extra={"extra_fields": {"job_id": job_id}})
                return job_id
            except Exception as exc:
                logger.warning(f"Redis dispatch fallback used: {exc}")

        self._in_memory_events.append(message)
        return job_id


queue_bridge = QueueBridge(settings.redis_url)
