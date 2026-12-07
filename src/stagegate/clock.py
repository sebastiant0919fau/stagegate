"""Injectable clock so time-based behaviour (FR-06) can be tested without sleeping."""
from datetime import datetime, timedelta, timezone


class Clock:
    def __init__(self, offset_hours: float = 0.0):
        self._offset = timedelta(hours=offset_hours)

    def now(self) -> datetime:
        return datetime.now(timezone.utc) + self._offset

    def advance(self, hours: float) -> None:
        self._offset += timedelta(hours=hours)


class FixedClock(Clock):
    def __init__(self, start: datetime):
        self._t = start

    def now(self) -> datetime:
        return self._t

    def advance(self, hours: float) -> None:
        self._t += timedelta(hours=hours)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse(s: str) -> datetime:
    return datetime.fromisoformat(s)
