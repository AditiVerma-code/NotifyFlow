from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.logging_config import get_logger
from app.models import DeadLetterEvent, JobExecution, Reminder, User
from app.queue_bridge import queue_bridge
from app.schemas import (
    ExecutionEventCreate,
    ExecutionOut,
    ReminderCreate,
    ReminderOut,
    ReminderUpdate,
)

router = APIRouter(prefix="/api/v1/reminders", tags=["reminders"])
logger = get_logger("notifyflow.reminders")


def _get_owned_reminder(db: Session, reminder_id: int, user_id: int) -> Reminder:
    reminder = db.scalar(
        select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user_id)
    )
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return reminder


@router.post("", response_model=ReminderOut, status_code=status.HTTP_201_CREATED)
def create_reminder(
    body: ReminderCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Reminder:
    reminder = Reminder(
        user_id=user.id,
        title=body.title,
        channel=body.channel,
        recipient=body.recipient,
        payload_json=body.payload_json,
        schedule_type=body.schedule_type,
        run_at=body.run_at,
        cron_expression=body.cron_expression,
        max_attempts=body.max_attempts,
        status="SCHEDULED",
    )
    with db.begin_nested() if db.in_transaction() else db.begin():
        db.add(reminder)
        db.flush()
        bull_id = queue_bridge.enqueue_reminder(reminder)
        db.add(
            JobExecution(
                reminder_id=reminder.id,
                bull_job_id=bull_id,
                attempt_number=1,
                state="QUEUED",
            )
        )
    db.commit()
    db.refresh(reminder)
    logger.info(
        "Created and scheduled reminder",
        extra={"extra_fields": {"reminder_id": reminder.id, "schedule_type": reminder.schedule_type}},
    )
    return reminder


@router.get("", response_model=list[ReminderOut])
def list_reminders(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Reminder]:
    return list(
        db.scalars(
            select(Reminder)
            .where(Reminder.user_id == user.id)
            .order_by(Reminder.created_at.desc())
        )
    )


@router.patch("/{reminder_id}", response_model=ReminderOut)
def update_reminder(
    reminder_id: int,
    body: ReminderUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Reminder:
    reminder = _get_owned_reminder(db, reminder_id, user.id)
    for field, val in body.model_dump(exclude_unset=True).items():
        setattr(reminder, field, val)
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    return reminder


@router.delete("/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reminder(
    reminder_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    reminder = _get_owned_reminder(db, reminder_id, user.id)
    db.delete(reminder)
    db.commit()


@router.get("/{reminder_id}/executions", response_model=list[ExecutionOut])
def list_executions(
    reminder_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[JobExecution]:
    _get_owned_reminder(db, reminder_id, user.id)
    return list(
        db.scalars(
            select(JobExecution)
            .where(JobExecution.reminder_id == reminder_id)
            .order_by(JobExecution.id.asc())
        )
    )


@router.post("/{reminder_id}/executions", response_model=ExecutionOut, status_code=201)
def record_execution_transition(
    reminder_id: int,
    body: ExecutionEventCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobExecution:
    """Persist worker retry, completion, or DLQ routing transitions transactionally."""
    reminder = _get_owned_reminder(db, reminder_id, user.id)
    execution = JobExecution(
        reminder_id=reminder.id,
        bull_job_id=body.bull_job_id,
        attempt_number=body.attempt_number,
        state=body.state,
        next_retry_delay_ms=body.next_retry_delay_ms,
        error_message=body.error_message,
    )
    reminder.status = body.state
    db.add(execution)
    if body.state == "DLQ_FAILED":
        db.add(
            DeadLetterEvent(
                reminder_id=reminder.id,
                bull_job_id=body.bull_job_id,
                attempts_made=body.attempt_number,
                failure_reason=body.error_message or "Exhausted exponential backoff retries",
            )
        )
    db.commit()
    db.refresh(execution)
    return execution
