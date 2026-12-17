import "dotenv/config";
import { Worker } from "bullmq";
import { Pool } from "pg";
import { createQueues, createRedisConnection, REMINDER_QUEUE_NAME } from "./queue.js";
import { evaluateRetryOrDlq } from "./retryPolicy.js";

const connection = createRedisConnection();
const { reminderQueue, dlqQueue } = createQueues(connection);
const pgPool = new Pool({ connectionString: process.env.DATABASE_URL });
const concurrency = Number(process.env.WORKER_CONCURRENCY || 4);

async function persistExecution(reminderId, bullJobId, attempt, state, nextDelayMs, errMsg) {
  await pgPool.query(
    `INSERT INTO job_executions (reminder_id, bull_job_id, attempt_number, state, next_retry_delay_ms, error_message)
     VALUES ($1, $2, $3, $4, $5, $6)`,
    [reminderId, String(bullJobId), attempt, state, nextDelayMs, errMsg]
  );
  await pgPool.query(`UPDATE reminders SET status = $1, updated_at = NOW() WHERE id = $2`, [state, reminderId]);
}

async function deliverReminder(job) {
  const { channel, recipient, payload } = job.data;
  if (payload?.simulateFailure) {
    throw new Error(`Simulated delivery failure for ${channel} -> ${recipient}`);
  }
  console.log(JSON.stringify({ event: "delivered", jobId: job.id, channel, recipient }));
}

const worker = new Worker(
  REMINDER_QUEUE_NAME,
  async (job) => {
    const attempt = job.attemptsMade + 1;
    await persistExecution(job.data.reminderId, job.id, attempt, "PROCESSING", null, null);
    await deliverReminder(job);
    await persistExecution(job.data.reminderId, job.id, attempt, "COMPLETED", null, null);
  },
  { connection, concurrency }
);

worker.on("failed", async (job, err) => {
  if (!job) return;
  const maxAttempts = job.opts.attempts || 5;
  const decision = evaluateRetryOrDlq(job.attemptsMade, maxAttempts);
  await persistExecution(
    job.data.reminderId,
    job.id,
    job.attemptsMade,
    decision.state,
    decision.nextRetryDelayMs,
    err.message
  );

  if (decision.action === "ROUTE_TO_DLQ") {
    await dlqQueue.add("dead-letter", { ...job.data, originalJobId: job.id, failureReason: err.message });
    await pgPool.query(
      `INSERT INTO dead_letter_events (reminder_id, bull_job_id, attempts_made, failure_reason)
       VALUES ($1, $2, $3, $4)`,
      [job.data.reminderId, String(job.id), job.attemptsMade, err.message]
    );
  }
});

// Bridge Redis list items published by FastAPI control plane into BullMQ delayed/recurring jobs
async function pollDispatchBridge() {
  const blocker = createRedisConnection();
  while (true) {
    const popped = await blocker.brpop("notifyflow:dispatch", 5);
    if (!popped) continue;
    const msg = JSON.parse(popped[1]);
    const opts =
      msg.schedule_type === "recurring" && msg.cron_expression
        ? { repeat: { pattern: msg.cron_expression }, attempts: msg.max_attempts || 5 }
        : { delay: msg.delay_ms || 0, attempts: msg.max_attempts || 5 };
    await reminderQueue.add(msg.bull_job_id, { reminderId: msg.reminder_id, ...msg }, opts);
  }
}

pollDispatchBridge().catch((e) => {
  console.error("Dispatch bridge stopped:", e);
  process.exit(1);
});
