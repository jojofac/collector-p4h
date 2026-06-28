import re
from datetime import datetime, timedelta, timezone


_DURATION_RE = re.compile(r"^(\d+)(h|d|w)$", re.IGNORECASE)


def parse_duration(value: str) -> timedelta:
    match = _DURATION_RE.match(value.strip())
    if not match:
        raise ValueError(f"Invalid duration '{value}'. Use forms like 24h, 7d, 2w.")
    amount = int(match.group(1))
    unit = match.group(2).lower()
    if unit == "h":
        return timedelta(hours=amount)
    if unit == "d":
        return timedelta(days=amount)
    return timedelta(weeks=amount)


def cutoff_from_duration(duration: str, *, now: datetime | None = None) -> datetime:
    reference = now or datetime.now(timezone.utc)
    return reference - parse_duration(duration)
