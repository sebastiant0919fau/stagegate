# Known limitations (stated plainly)

| Area | Limitation | Why it matters |
|---|---|---|
| AI assist | Ships a keyword heuristic, not a language model. Absence of keywords is not evidence of safety. | It demonstrates the control boundary, not model quality. An LLM implementation can be dropped in behind the `Classifier` interface; none is claimed here. |
| Authentication | Demo mode issues one random token per role at first run. No passwords, SSO, TLS or rate limiting. | Fine for a local demo; not for production (SECURITY.md). |
| NFR-05 usability | The 90% task-completion usability test was **not run**. | Claim is "designed for", not "verified". |
| NFR-09 availability | 99% business-hours availability is a deployment property; the prototype has no HA, backups or monitoring. | Not verified. |
| NFR-10 retention | Retention is enforced by never deleting (no purge path). No archival or backup tooling. | Real retention needs infrastructure. |
| Notifications | Written to an outbox table and the audit log; no email/Slack sender. | FR-06 is verified at the outbox, not at a person's inbox. |
| Escalation timing | The sweep is run on demand (button / endpoint). A scheduler (cron) must call it for real use. | "Exactly at threshold" is tested with an injected clock. |
| Tracker integration | A file mirror stands in for a real tracker (Jira/Asana). | Demonstrates the retry/never-changes-readiness behaviour only. |
| Scale | SQLite, one process. Performance measured at ~1-2 ms per determination on a laptop-class sandbox. | Not a load test. |
| Proof of demand | One practitioner conversation plus public industry figures. | Evidence of need, not market size. |
