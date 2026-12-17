<div align="center">

# ⚡ NotifyFlow — Distributed Reminder Processing Backend

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Node.js](https://img.shields.io/badge/Node.js-20%2B-339933?logo=node.js&logoColor=white)](https://nodejs.org/)
[![BullMQ](https://img.shields.io/badge/BullMQ-Redis%20Queues-DC382D?logo=redis&logoColor=white)](https://docs.bullmq.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

*A fault-tolerant distributed task-scheduling and reminder delivery platform combining an authenticated **FastAPI** control plane, **Redis + BullMQ** delayed/recurring worker pools, exponential-backoff retries, **Dead-Letter Queue (DLQ)** routing, and transactional **PostgreSQL** execution tracking.*

</div>

---

## 🏗️ Architecture

```mermaid
flowchart LR
    Client["Client / Scheduler API Caller"] -->|JWT + Validated JSON| API["FastAPI Control Plane"]
    API -->|Transactional CRUD| PG[("PostgreSQL<br/>users / reminders / job_executions")]
    API -->|Enqueue Delayed / Cron Job| Redis[("Redis Queue<br/>notifyflow:reminders")]
    Redis -->|Dispatch| Worker["Node.js BullMQ Worker Pool"]
    Worker -->|Success| PG
    Worker -->|Transient Failure: Exponential Backoff| Redis
    Worker -->|Max Attempts Exhausted| DLQ[("Redis DLQ<br/>notifyflow:dlq")]
    DLQ -->|Persist Failure Audit| PG
```

---

## ✨ Key Capabilities

| Component | Implementation | Guarantee |
|---|---|---|
| **Control Plane API** | FastAPI + Pydantic v2 + JWT Auth | Strict schema validation, structured JSON logging, atomic DB commits |
| **Scheduling Engine** | Node.js + BullMQ + Redis | Delayed (`delayMs`) and recurring (`cron` / `every`) reminder jobs |
| **Retry & Resilience** | Exponential backoff (`2^n * baseDelay` + jitter) | Prevents thundering-herd retries on downstream delivery outages |
| **Dead-Letter Routing** | Dedicated `notifyflow-dlq` queue + DB audit | Exhausted jobs route cleanly to DLQ with error stack & attempt history |
| **State Tracking** | PostgreSQL (`job_executions`, `dead_letter_events`) | Persistent lifecycle visibility: `SCHEDULED` → `PROCESSING` → `RETRYING` → `COMPLETED` / `DLQ_FAILED` |

---

## 📂 Project Structure

```text
NotifyFlow/
├── api/                     # Python FastAPI REST control plane & tests
│   ├── app/
│   │   ├── auth.py          # JWT token issuing & PBKDF2-SHA256 verification
│   │   ├── db.py            # SQLAlchemy transactional session & PostgreSQL/SQLite support
│   │   ├── models.py        # User, Reminder, JobExecution, DeadLetterEvent ORM models
│   │   ├── queue_bridge.py  # Redis/BullMQ enqueue adapter
│   │   ├── routers/         # /api/v1/auth & /api/v1/reminders endpoints
│   │   └── schemas.py       # Strict Pydantic request/response contracts
│   └── tests/               # Pytest suite for CRUD, auth, and transactional state
├── worker/                  # Node.js BullMQ worker pool & DLQ router
│   ├── src/
│   │   ├── queue.js         # Primary + DLQ BullMQ queue definitions
│   │   ├── retryPolicy.js   # Exponential backoff & DLQ decision policy
│   │   └── worker.js        # Concurrent BullMQ workers & PostgreSQL state sync
│   └── tests/               # Node built-in test runner suite
├── database/
│   └── schema.sql           # Relational PostgreSQL schema & indexes
└── docker-compose.yml       # Full stack: PostgreSQL + Redis + FastAPI + BullMQ Worker
```

---

## 🚀 Quickstart

### 1. Run with Docker Compose (Full Stack)
```bash
docker compose up --build
```

### 2. Run API Locally & Execute Tests
```bash
cd api
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload
```

### 3. Run Worker Tests (Node.js)
```bash
cd worker
npm install
npm test
```

---

## 🔌 API Endpoints

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | Public | Liveness & DB readiness check |
| `POST` | `/api/v1/auth/register` | Public | Register user account |
| `POST` | `/api/v1/auth/login` | Public | Issue JWT bearer token |
| `POST` | `/api/v1/reminders` | JWT | Create & schedule delayed/recurring reminder |
| `GET` | `/api/v1/reminders` | JWT | List user's reminders & latest execution state |
| `PATCH` | `/api/v1/reminders/{id}` | JWT | Update reminder schedule or payload |
| `DELETE` | `/api/v1/reminders/{id}` | JWT | Cancel & delete reminder |
| `GET` | `/api/v1/reminders/{id}/executions` | JWT | Audit trail of retries & DLQ routing |
