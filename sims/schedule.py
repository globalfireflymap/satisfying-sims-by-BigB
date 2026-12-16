"""US-prime-time slot calculation (DST-safe, uses the IANA tz database)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


def parse_iso(s: str) -> datetime:
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(second=0, microsecond=0)


def to_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slots_for(cfg: dict, day) -> list[str]:
    by_weekday = cfg.get("slots_by_weekday") or {}
    slots = by_weekday.get(str(day.weekday())) or cfg.get("slots") or ["17:00"]
    return sorted(slots)


def slot_utc(cfg: dict, day, hhmm: str) -> datetime:
    tz = ZoneInfo(cfg["timezone"])
    hh, mm = (int(x) for x in hhmm.split(":"))
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz).astimezone(timezone.utc)


def next_slots(cfg: dict, now: datetime, taken, n: int = 1, horizon_days: int = 180) -> list[datetime]:
    """Next `n` free publish slots at least `min_lead_minutes` in the future."""
    tz = ZoneInfo(cfg["timezone"])
    lead = timedelta(minutes=int(cfg.get("min_lead_minutes", 60)))
    taken_set = {parse_iso(t) if isinstance(t, str) else t for t in taken}
    start = now.astimezone(tz).date()
    out: list[datetime] = []
    for d in range(horizon_days):
        day = start + timedelta(days=d)
        for s in _slots_for(cfg, day):
            dt = slot_utc(cfg, day, s)
            if dt >= now + lead and dt not in taken_set:
                out.append(dt)
                if len(out) >= n:
                    return out
    return out


def pick_slot(cfg: dict, now: datetime, taken, wanted: str | None = None, log=print) -> datetime:
    """Use the video's own publish time when it is valid, else the next automatic slot."""
    taken_set = {parse_iso(t) if isinstance(t, str) else t for t in taken}
    if wanted:
        try:
            dt = parse_iso(wanted)
        except ValueError:
            log(f"   ! publish time {wanted!r} is not a valid date - using the next automatic slot")
        else:
            lead = timedelta(minutes=int(cfg.get("min_lead_minutes", 60)))
            if dt < now + lead:
                log(f"   ! publish time {wanted} is in the past or too soon - using the next automatic slot")
            elif dt in taken_set:
                log(f"   ! publish time {wanted} is already used by another video - using the next automatic slot")
            else:
                return dt
    return next_slot(cfg, now, taken_set)


def next_slot(cfg: dict, now: datetime, taken) -> datetime:
    slots = next_slots(cfg, now, taken, 1)
    if not slots:
        raise RuntimeError("No free publish slot found")
    return slots[0]
