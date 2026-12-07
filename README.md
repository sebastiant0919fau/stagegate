# StageGate: stage-gate compliance checker for marketing campaign approvals

> CEN 4010 final project (Sebastian Thomas). **Repository:** https://github.com/sebastiant0919fau/stagegate | **Run it locally:** see Quick start below (no hosting needed)

Marketing assets need up to three human reviews (Legal, Brand, Regional) before launch. Today those are requested over Slack and email, and under deadline pressure one gets skipped. **StageGate verifies that the required human reviews actually happened.** It does not review anything and never approves anything.

![before and after](docs/diagrams/01_before_after.png)

## What it does
1. **Decides which reviews an asset needs** from its type, regions and content flags, using a versioned rules table.
2. **Tracks each review** (Not Started, In Progress, Completed, Rejected) by the one role allowed to change it.
3. **Blocks "Ready to Launch"** while any required review is not Completed, and alerts the Campaign Manager and Marketing Ops.
4. **Lets only a Marketing Director override**, and only with a written reason.
5. **Escalates** reviews open for 48 hours or more.
6. **Keeps a tamper-evident audit trail** of every change, denial, notification and override.

An optional **AI suggestion** can propose content flags from asset copy. It is advisory: the Campaign Manager must confirm it, and the module has no write path to the database (enforced by a test).

## Quick start (about 60 seconds)
Prerequisites: Python 3.10 or newer. No pip packages are needed to run it.

```bash
git clone https://github.com/sebastiant0919fau/stagegate.git && cd stagegate
make run                      # or: PYTHONPATH=src python3 -m stagegate serve
# open http://127.0.0.1:8000
```
First run creates `.stagegate/` (git-ignored) with the database and one random demo token per role. Use the "Signed in as" dropdown to switch roles. `make reset` wipes it.

**Guided demo path (5 minutes)**
1. As `campaign_manager1`: *Register asset*. Paste "Save 20% off, guaranteed results" and click *Suggest flags*. Review the purple SUGGESTION box, register. Note the required stages and which rules fired.
2. As `legal_reviewer1` then `brand_reviewer1`: Start and Complete each stage. Status flips to READY TO LAUNCH only after the last one.
3. Register a Mexico display ad. As `brand_reviewer1` try to start REGIONAL: **403 and an audit entry**.
4. As the Campaign Manager click *Request Ready to Launch* with REGIONAL open: **blocked**.
5. As `marketing_director1` try *Override* with an empty reason (**refused**), then with a real one (**accepted, logged**).
6. Click demo clock `+49h`, then as `marketing_ops1` open *Operations* and run the sweep. Check the audit chain banner.

Or run it scripted: `make demo` (with the server running) writes `docs/evidence/demo_transcript.txt`.

## Test
```bash
pip install pytest           # only dev dependency
make test                    # 74 tests, about 3 seconds
make mutation                # breaks the code 11 ways, confirms tests notice
make evidence                # regenerates docs/evidence/traceability_matrix.md
```

## Architecture
![architecture](docs/diagrams/03_architecture_pipeline.png)

StageGate is the course's **Canonical Architecture (6): Case and Workflow Intelligence Agentic AI Pipeline**. Details, element-to-component-to-requirement map and more diagrams (context, container, component, sequence, state, ER, deployment): [`docs/architecture.md`](docs/architecture.md).

```
src/stagegate/   service.py  gate.py  rules.py  auth.py  audit.py  ai_assist.py  integration.py  server.py  web/
rules/           rules_v1.json  rules_v2.json        (rules are data, not code)
tests/           one file per requirement group; test names carry the FR/NFR id
scripts/         demo.py  gen_traceability.py  mutation_check.py
docs/            architecture, design-changes, ai-usage-log, known-limitations, evidence/, diagrams/
```

## Configuration (environment variables)
| Variable | Default | Meaning |
|---|---|---|
| `STAGEGATE_PORT` / `STAGEGATE_HOST` | 8000 / 127.0.0.1 | Listen address |
| `STAGEGATE_STALL_HOURS` | 48 | Escalation threshold (FR-06) |
| `STAGEGATE_DB`, `STAGEGATE_STATE_DIR` | `.stagegate/...` | Storage location |
| `STAGEGATE_DEMO` | 1 | Enables demo user switcher and clock control. **Set to 0 outside a demo.** |

## Data guidance
Use synthetic data only. `data/sample_assets.json` contains invented assets. Do not enter customer personal data; the system stores only asset metadata and review status (NFR-01). Demo tokens are generated at run time and never committed.

## Requirements status
Functional requirements FR-01 to FR-08 are implemented and tested. Of the non-functional requirements, NFR-01, 02, 03, 04, 06, 07, 08 and 10 are tested; **NFR-05 (usability study) and NFR-09 (availability) are not verified**. See [`docs/known-limitations.md`](docs/known-limitations.md) and [`docs/evidence/traceability_matrix.md`](docs/evidence/traceability_matrix.md).

## Using AI responsibly here
AI helped write code, tests and diagrams. What it did, what I checked, and what I rejected is recorded in [`docs/ai-usage-log.md`](docs/ai-usage-log.md). Design changes forced by implementation are in [`docs/design-changes.md`](docs/design-changes.md).

## Contributing, security, license
[CONTRIBUTING.md](CONTRIBUTING.md) | [SECURITY.md](SECURITY.md) | [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | [MIT License](LICENSE)
