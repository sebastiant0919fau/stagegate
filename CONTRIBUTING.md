# Contributing

StageGate is a course prototype, but it is kept maintainable on purpose.

1. **Start from a requirement.** Every change should name the FR/NFR it serves (see `docs/architecture.md`). If a change needs a requirement to move, record it in `docs/design-changes.md` with the reason and effect.
2. **Test first for behaviour.** Name tests after what they cover (`test_fr04_...`) so `make evidence` keeps the traceability matrix honest.
3. **Keep the AI boundary.** `ai_assist.py` may import only `re` and `typing`. Nothing may set a stage to `COMPLETED` except `service.update_stage`, and nothing may set `READY_TO_LAUNCH` except through `gate.evaluate`. Tests enforce both.
4. **Using AI assistance is fine; unread AI output is not.** Read it, run it, and add an entry to `docs/ai-usage-log.md` (what was asked, what you changed or rejected, how you checked).
5. **Data.** Synthetic data only. Never commit `.stagegate/`, tokens, keys or customer information.
6. Run `make lint test mutation` before opening a pull request.
