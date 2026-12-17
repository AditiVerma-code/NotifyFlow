import test from "node:test";
import assert from "node:assert/strict";
import { computeExponentialBackoffMs, evaluateRetryOrDlq } from "../src/retryPolicy.js";

test("exponential backoff doubles deterministically and caps at maxDelay", () => {
  assert.equal(computeExponentialBackoffMs(1, 2000, 60000), 2000);
  assert.equal(computeExponentialBackoffMs(2, 2000, 60000), 4000);
  assert.equal(computeExponentialBackoffMs(3, 2000, 60000), 8000);
  assert.equal(computeExponentialBackoffMs(10, 2000, 60000), 60000);
});

test("evaluateRetryOrDlq routes to DLQ once maxAttempts is reached", () => {
  const retry = evaluateRetryOrDlq(2, 5, 2000);
  assert.equal(retry.action, "RETRY_EXPONENTIAL");
  assert.equal(retry.state, "RETRYING");
  assert.equal(retry.nextRetryDelayMs, 4000);

  const dlq = evaluateRetryOrDlq(5, 5, 2000);
  assert.equal(dlq.action, "ROUTE_TO_DLQ");
  assert.equal(dlq.state, "DLQ_FAILED");
  assert.equal(dlq.nextRetryDelayMs, null);
});
