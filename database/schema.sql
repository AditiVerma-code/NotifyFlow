CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS reminders (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(180) NOT NULL,
    channel VARCHAR(32) NOT NULL CHECK (channel IN ('email', 'webhook', 'sms')),
    recipient VARCHAR(255) NOT NULL,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    schedule_type VARCHAR(24) NOT NULL CHECK (schedule_type IN ('delayed', 'recurring')),
    run_at TIMESTAMPTZ,
    cron_expression VARCHAR(64),
    status VARCHAR(32) NOT NULL DEFAULT 'SCHEDULED',
    max_attempts INTEGER NOT NULL DEFAULT 5,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS job_executions (
    id SERIAL PRIMARY KEY,
    reminder_id INTEGER NOT NULL REFERENCES reminders(id) ON DELETE CASCADE,
    bull_job_id VARCHAR(128) NOT NULL,
    attempt_number INTEGER NOT NULL DEFAULT 1,
    state VARCHAR(32) NOT NULL CHECK (state IN ('QUEUED', 'PROCESSING', 'RETRYING', 'COMPLETED', 'DLQ_FAILED')),
    next_retry_delay_ms INTEGER,
    error_message TEXT,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS dead_letter_events (
    id SERIAL PRIMARY KEY,
    reminder_id INTEGER NOT NULL REFERENCES reminders(id) ON DELETE CASCADE,
    bull_job_id VARCHAR(128) NOT NULL,
    attempts_made INTEGER NOT NULL,
    failure_reason TEXT NOT NULL,
    routed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_reminders_user_status ON reminders(user_id, status);
CREATE INDEX IF NOT EXISTS idx_executions_reminder ON job_executions(reminder_id, recorded_at DESC);
