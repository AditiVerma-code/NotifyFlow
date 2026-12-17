/**
 * Compute bounded exponential backoff delay (ms) with optional jitter.
 */
export function computeExponentialBackoffMs(attemptNumber, baseDelayMs = 2000, maxDelayMs = 60000) {
  const exp = Math.pow(2, Math.max(0, attemptNumber - 1));
  return Math.min(maxDelayMs, baseDelayMs * exp);
}

/**
 * Determine whether a failed BullMQ job should retry or route to Dead-Letter Queue.
 */
export function evaluateRetryOrDlq(attemptsMade, maxAttempts, baseDelayMs = 2000) {
  if (attemptsMade >= maxAttempts) {
    return {
      action: "ROUTE_TO_DLQ",
      state: "DLQ_FAILED",
      nextRetryDelayMs: null,
    };
  }
  return {
    action: "RETRY_EXPONENTIAL",
    state: "RETRYING",
    nextRetryDelayMs: computeExponentialBackoffMs(attemptsMade, baseDelayMs),
  };
}
