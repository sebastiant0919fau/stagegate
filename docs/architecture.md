# Architecture

![pipeline](diagrams/03_architecture_pipeline.png)

Six stages (intake, rules retrieval, AI-assisted processing, checking, human review, result production) with two cross-cutting controls (access control and the audit log).

| Component | File | Requirements |
|---|---|---|
| Intake Interface | `server.py`, `web/` | FR-01 |
| Rules Table + Rules Engine | `rules.py`, `rules/*.json` | FR-02, NFR-03 |
| AI Classification Assist | `ai_assist.py` | NFR-07 |
| Asset & Stage Registry | `service.py`, `db.py` | FR-03 |
| Gate Check | `gate.py` | FR-04, NFR-08 |
| Override | `service.override` | FR-05 |
| Notification & Escalation | `service.run_sweep` | FR-06 |
| Audit Log | `audit.py` | FR-07, NFR-10 |
| Identity & Access Control | `auth.py` | FR-08, NFR-02 |
| Integration Adapter | `integration.py` | stretch goal |

More diagrams: `diagrams/` (context, container, component, sequence x3, state x2, ER, deployment). Sources (`.dot`, `.mmd`, `draw_pipeline.py`) are committed.

## Request flow
`server.py` authenticates the bearer token, then calls one `StageGate` method. Each method: authorize, validate, change state, append audit event, commit. A refused action is audited too.

## Rules table format
A rule fires when ANY listed condition matches. Conditions: `flag`, `type_in`, `region_in`, `region_not_home`. Publishing validates the table and requires the next sequential version.
