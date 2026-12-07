# Architecture

![pipeline](diagrams/03_architecture_pipeline.png)

Six stages (intake, rules retrieval, AI-assisted processing, checking, human review, result production) with two cross-cutting controls (access control and the audit log).

Chosen course architecture: **Canonical Architecture (6), Case and Workflow Intelligence Agentic AI Pipeline** (the "Decision Intelligence" pipeline (4) supplies the idea of a policy engine plus an authorized decision maker, which is the gate plus the Director override).

| Canonical element | StageGate component | Code | Requirements |
|---|---|---|---|
| Case Intake Service | Intake Interface (+ optional AI flag suggestion) | `server.py`, `web/`, `service.register_asset` | FR-01 |
| Case Record + State Store | Asset & Stage Registry (SQLite) | `db.py`, `service.py` | FR-03, NFR-04 |
| Workflow Orchestrator | Rules Engine + Rules Table + Gate Check. GenAI only proposes flags; rules decide | `rules.py`, `gate.py`, `ai_assist.py` | FR-02, FR-04, NFR-03, NFR-07, NFR-08 |
| Task + Queue Service | One review task per required stage, owned by a role (`GET /api/tasks`) | `service.my_tasks`, `service.update_stage` | FR-03, FR-08 |
| Deadline + SLA Monitor | Escalation sweep (48h, configurable) | `service.run_sweep` | FR-06 |
| Human Workbench | Reviewer Workspace + Director Override Console | `web/`, `service.override` | FR-05 |
| Outcome + Audit Record | Hash-chained audit log, readiness, override record | `audit.py` | FR-07, NFR-10 |
| (extra) Identity & Access Control | Authenticate, authorize role to action / stage | `auth.py` | FR-08, NFR-02 |
| (extra) Integration Adapter | Tracker status mirror | `integration.py` | stretch goal |

More diagrams: `diagrams/` (context, container, component, sequence x3, state x2, ER, deployment). Sources (`.dot`, `.mmd`, `draw_pipeline.py`) are committed.

## Request flow
`server.py` authenticates the bearer token, then calls one `StageGate` method. Each method: authorize, validate, change state, append audit event, commit. A refused action is audited too.

## Rules table format
A rule fires when ANY listed condition matches. Conditions: `flag`, `type_in`, `region_in`, `region_not_home`. Publishing validates the table and requires the next sequential version.
