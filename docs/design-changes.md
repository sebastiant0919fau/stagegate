# Design changes since Assignment 2

Each change was triggered by something found while implementing or testing, not by taste.

| ID | Assignment 2 said | What implementation showed | Change | Effect |
|---|---|---|---|---|
| DC-1 | "Ready to Launch" could be reached by a manual request or automatically on the last approval | Two writers of one status invites divergence | The Gate Check is the **only** writer of `overall_status`; it is recomputed after every change. The Campaign Manager's "request Ready to Launch" re-runs the gate and, if blocked, alerts. | One code path to audit (NFR-08). Test: `test_nfr08_gate_is_the_only_writer_of_overall_status`. |
| DC-2 | On resubmission only the Rejected stage returns to In Progress | A revised asset invalidates approvals given to the old content; an old override would also silently carry over | Resubmission increments a `revision`, resets **all** required stages to Not Started, voids any override, and re-runs the Rules Engine on the current rules version. | Stricter and safer. Costs reviewers a repeat review. Tests: `test_dc2_*`, `test_fr05_resubmission_voids_the_override`. |
| DC-3 | Rules Table "versioned" | Needed a concrete rule for what happens to in-flight assets | Assets keep the version used at intake; a resubmission records a *new* determination while the old one stays in the history. | Reconstructable for audit (NFR-03). |
| DC-4 | Audit log "append-only" | A policy statement is not a control | Database triggers reject UPDATE/DELETE, and each row carries a SHA-256 hash of the previous row so tampering is detectable even by someone who drops the triggers. | NFR-10 enforced in code. Test: `test_nfr10_hash_chain_detects_tampering_...`. |
| DC-5 | Stage rejection had no rule about comments | Reviewers could reject with no explanation, leaving the Campaign Manager stuck | A rejection requires a non-empty comment. | Better actionability. |
| DC-6 | AI "flags" fed the Rules Engine after confirmation | Needed a record of whether the human changed the AI's answer | Assets store `flags_source` (manual / confirmed / edited) and the original suggestion. | Lets Ops see how often humans override the AI. |
| DC-7 | Architecture drawn as an ad hoc six-stage pipeline | The course guide defines eight canonical architectures; this project is a Case and Workflow pipeline (6) | Redrew the architecture with the canonical element names and added a Task + Queue view (`GET /api/tasks`) so every canonical element has a concrete component | Architecture is checkable against the course model. Test: `test_fr03_task_queue_...`. |
