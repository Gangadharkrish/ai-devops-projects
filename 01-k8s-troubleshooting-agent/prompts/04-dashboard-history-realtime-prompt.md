# 04-prompt-dashboard-history-realtime.md

> Modified from the original 04-insfoge-backend-prompt.md: InsForge is replaced
> with SQLite (history) and Server-Sent Events (realtime), and auth is skipped.

## Context

The backend can now:

```text
Investigate Kubernetes
        ↓
Collect Evidence
        ↓
AI Reasoning
        ↓
Root Cause Analysis
        ↓
Suggested Fix
```

Architecture:

```text
Frontend
    ↓
FastAPI Backend (Orchestrator)
    ↓
Kubernetes Investigation Layer
    ↓
AI Kubernetes Agent
    ↓
LLM Reasoning
(OpenRouter API, own key)
    ↓
Root Cause + Suggested Fix
```

Goal:

We now want to turn this into a **real application experience**.

Users should be able to:

```text
Click Investigate
        ↓
See live investigation progress
        ↓
Receive diagnosis
        ↓
View investigation history
```

Do NOT use InsForge or any hosted backend. Use:

```text
Investigation History  → SQLite via SQLAlchemy (file: backend/data/investigations.db)
Realtime Updates       → FastAPI Server-Sent Events (SSE)
Authentication         → none for now (local use only)
```

---

## Goal

Build the **Frontend Dashboard + API Integration**.

Implement:

```text
Minimal Dashboard
Realtime Investigation Progress
Investigation History
Frontend → Backend Integration
```

Keep UI minimal and clean.

Do not overengineer.

---

## Requirements

### 1. Authentication (skipped)

Do not add authentication in this step. The app runs locally or inside a
local kind cluster only.

Keep the code structured so auth can be added later (for example, a
FastAPI dependency on protected routes).

---

### 2. Investigation Dashboard

Build a minimal professional dashboard.

UI sections:

### Header

```text
AI Kubernetes Agent
```

### Main CTA

Button:

```text
[ Investigate Cluster ]
```

### Investigation Progress

Show realtime progress.

Example:

```text
✓ Checking Pods
✓ Reading Logs
✓ Analyzing Events
✓ Inspecting Deployments
✓ Checking Networking
✓ AI Reasoning
✓ Root Cause Found
```

Progress should update while backend investigation runs.

Use Server-Sent Events:

- Backend: `GET /investigate/stream?cluster=<context>` streams one event per
  step (`{"step": "Checking Pods", "status": "done"}`), then a final
  `diagnosis` event with the full result.
- Frontend: use the browser `EventSource` API to show each step as it arrives.

---

### 3. Root Cause Card

Display:

```text
Root Cause
Explanation
Suggested Fix
kubectl Command
Confidence Score
```

Example:

```text
Root Cause:
DATABASE_URL missing

Explanation:
Application failed during startup.

Suggested Fix:
Add missing environment variable.

Command:
kubectl edit deployment payment-service

Confidence:
92%
```

Keep styling clean and beginner friendly.

No complex UI.

---

### 4. Investigation History

Save investigations in SQLite using SQLAlchemy.

Table `investigations`:

```text
id
timestamp
cluster
namespace
root_cause
confidence
status
```

Add `GET /history` returning the 20 most recent investigations.

Store the SQLite file in `backend/data/` and add it to `.gitignore`.
In Docker Compose, mount `backend/data/` as a volume so history survives restarts.

Display recent investigations.

Example:

```text
Previous Investigations

ImagePullBackOff
CrashLoopBackOff
OOMKilled
```

Simple history table is enough.

No advanced filters.

---

### 5. Frontend API Integration

Frontend should call:

```http
POST /investigate
```

Flow:

```text
User clicks button
        ↓
Frontend API call
        ↓
Backend investigation
        ↓
Realtime progress updates
        ↓
Diagnosis returned
        ↓
UI updates
```

Handle:

```text
Loading state
API failures
Empty response
Timeouts
```

---

## Frontend Expectations

Minimal professional UI.

Example layout:

```text
------------------------------------

AI Kubernetes Agent

[ Investigate Cluster ]

Investigation Status

✓ Checking Pods
✓ Reading Logs
✓ AI Reasoning

Diagnosis

Root Cause:
CrashLoopBackOff

Fix:
Update env variable

Confidence:
92%

Recent Investigations
---------------------
ImagePullBackOff
OOMKilled

------------------------------------
```

Simple.

Professional.

Easy to explain in a YouTube tutorial.

---

## Constraints

DO NOT change working backend investigation logic.

DO NOT change AI reasoning flow.

DO NOT overengineer UI.

DO NOT add charts.

DO NOT add complex state management.

Do NOT use InsForge or any other hosted backend.

Use only:

```text
SQLite (SQLAlchemy)   → investigation history
Server-Sent Events    → realtime updates
```

FastAPI must remain the orchestrator.

DO NOT BREAK EXISTING CODE.

Only extend functionality.

---

## Expected Result

Users should now be able to:

```text
Open Dashboard
        ↓
Click Investigate
        ↓
Watch realtime progress
        ↓
Receive diagnosis
        ↓
See investigation history
```

The system should now feel like:

> A real AI-powered Kubernetes troubleshooting product.
