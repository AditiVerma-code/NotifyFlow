import { Queue } from "bullmq";
import IORedis from "ioredis";

export const REMINDER_QUEUE_NAME = "notifyflow-reminders";
export const DLQ_QUEUE_NAME = "notifyflow-dlq";

export function createRedisConnection(redisUrl = process.env.REDIS_URL || "redis://127.0.0.1:6379") {
  return new IORedis(redisUrl, { maxRetriesPerRequest: null });
}

export function createQueues(connection) {
  const reminderQueue = new Queue(REMINDER_QUEUE_NAME, {
    connection,
    defaultJobOptions: {
      attempts: 5,
      backoff: { type: "exponential", delay: 2000 },
      removeOnComplete: 500,
      removeOnFail: false,
    },
  });

  const dlqQueue = new Queue(DLQ_QUEUE_NAME, { connection });
  return { reminderQueue, dlqQueue };
}
