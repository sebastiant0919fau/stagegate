"""Gate Check Service: the single place that decides launch-readiness (FR-04, NFR-08).

evaluate() is a pure function. Ready is true only if every required stage is COMPLETED,
or an active, justified Director override exists. There is no other path to READY_TO_LAUNCH.
"""
READY = "READY_TO_LAUNCH"
NOT_READY = "NOT_LAUNCH_READY"


def evaluate(required: list[str], stage_status: dict[str, str], override_active: bool) -> dict:
    missing = [s for s in required if stage_status.get(s) != "COMPLETED"]
    if not missing:
        return {"ready": True, "basis": "all_required_stages_completed", "missing": [], "status": READY}
    if override_active:
        return {"ready": True, "basis": "director_override", "missing": missing, "status": READY}
    return {"ready": False, "basis": None, "missing": missing, "status": NOT_READY}
