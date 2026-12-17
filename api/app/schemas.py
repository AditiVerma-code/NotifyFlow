from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ReminderCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    channel: Literal["email", "webhook", "sms"]
    recipient: str = Field(min_length=3, max_length=255)
    payload_json: dict[str, Any] = Field(default_factory=dict)
    schedule_type: Literal["delayed", "recurring"]
    run_at: Optional[datetime] = None
    cron_expression: Optional[str] = None
    max_attempts: int = Field(default=5, ge=1, le=10)

    @model_validator(mode="after")
    def validate_schedule_fields(self) -> "ReminderCreate":
        if self.schedule_type == "delayed" and self.run_at is None:
            raise ValueError("Delayed reminders require 'run_at'.")
        if self.schedule_type == "recurring" and not self.cron_expression:
            raise ValueError("Recurring reminders require 'cron_expression'.")
        return self


class ReminderUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=180)
    recipient: Optional[str] = Field(default=None, min_length=3, max_length=255)
    payload_json: Optional[dict[str, Any]] = None
    run_at: Optional[datetime] = None
    cron_expression: Optional[str] = None


class ExecutionEventCreate(BaseModel):
    bull_job_id: str
    attempt_number: int = Field(ge=1)
    state: Literal["QUEUED", "PROCESSING", "RETRYING", "COMPLETED", "DLQ_FAILED"]
    next_retry_delay_ms: Optional[int] = None
    error_message: Optional[str] = None


class ExecutionOut(BaseModel):
    id: int
    bull_job_id: str
    attempt_number: int
    state: str
    next_retry_delay_ms: Optional[int]
    error_message: Optional[str]
    recorded_at: datetime

    model_config = {"from_attributes": True}


class ReminderOut(BaseModel):
    id: int
    title: str
    channel: str
    recipient: str
    payload_json: dict[str, Any]
    schedule_type: str
    run_at: Optional[datetime]
    cron_expression: Optional[str]
    status: str
    max_attempts: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
