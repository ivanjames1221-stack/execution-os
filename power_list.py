"""
Power List: strict daily execution. Exactly 5 tasks. 5/5 = WIN, else LOSS.
"""
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import uuid4

from storage import load_data, save_data


def get_power_day(d: date) -> Optional[Dict[str, Any]]:
    """Return power_list entry for date, or None if not configured."""
    data = load_data()
    pl = data.get("power_list") or {}
    days = pl.get("days") or {}
    return days.get(str(d))


def set_power_day(d: date, payload: Dict[str, Any]) -> None:
    """Write power_list entry for date."""
    data = load_data()
    pl = data.get("power_list") or {}
    days = pl.get("days") or {}
    days[str(d)] = payload
    pl["days"] = days
    data["power_list"] = pl
    save_data(data)


def compute_power_result(power_day: Dict[str, Any], is_past: bool) -> Optional[str]:
    """
    Return "WIN" | "LOSS" | None.
    WIN only if locked and all 5 items completed.
    LOSS if locked and not all complete (or day in past with any incomplete).
    None if not locked.
    """
    if not power_day.get("locked"):
        return None
    items = power_day.get("items") or []
    if len(items) != 5:
        return "LOSS"
    all_done = all(item.get("completed") for item in items)
    return "WIN" if all_done else "LOSS"


def _build_items(cleaned: List[str]) -> List[Dict[str, Any]]:
    """Build 5 power list items from cleaned text list."""
    return [
        {
            "id": str(uuid4()),
            "text": text,
            "completed": False,
            "completed_at": None,
            "habit_formed": False,
        }
        for text in cleaned
    ]


def save_power_day(d: date, items_text: List[str]) -> bool:
    """Save draft: exactly 5 non-empty texts, create/update day with locked=False. Returns False if day is already locked."""
    existing = get_power_day(d)
    if existing and existing.get("locked"):
        return False
    cleaned = [str(t).strip() for t in items_text if str(t).strip()]
    if len(cleaned) != 5:
        return False
    items = _build_items(cleaned)
    set_power_day(d, {"locked": False, "items": items, "result": None})
    return True


def lock_power_day(d: date, items_text: List[str]) -> bool:
    """Validate exactly 5 non-empty texts, create/overwrite day with locked=True. Returns True on success. Returns False if already locked."""
    existing = get_power_day(d)
    if existing and existing.get("locked"):
        return False
    cleaned = [str(t).strip() for t in items_text if str(t).strip()]
    if len(cleaned) != 5:
        return False
    items = _build_items(cleaned)
    set_power_day(d, {"locked": True, "items": items, "result": None})
    return True


def toggle_item_complete(d: date, item_id: str, complete: bool) -> bool:
    """Set item completed state. Only allowed for same day (today). Returns True if updated."""
    today = date.today()
    if d != today:
        return False
    power_day = get_power_day(d)
    if not power_day or not power_day.get("locked"):
        return False
    items = power_day.get("items") or []
    for item in items:
        if item.get("id") == item_id:
            item["completed"] = complete
            item["completed_at"] = datetime.now().isoformat(timespec="seconds") if complete else None
            set_power_day(d, power_day)
            return True
    return False


def set_item_habit_formed(d: date, item_id: str) -> bool:
    """Mark item as habit_formed=True."""
    power_day = get_power_day(d)
    if not power_day:
        return False
    items = power_day.get("items") or []
    for item in items:
        if item.get("id") == item_id:
            item["habit_formed"] = True
            set_power_day(d, power_day)
            return True
    return False


def get_win_streak() -> int:
    """Current WIN streak: consecutive WIN days ending today."""
    today_str = str(date.today())
    data = load_data()
    pl = data.get("power_list") or {}
    days = pl.get("days") or {}
    streak = 0
    d = date.today()
    while True:
        d_str = str(d)
        entry = days.get(d_str)
        result = None
        if entry and entry.get("locked"):
            result = compute_power_result(entry, d < date.today())
        if result != "WIN":
            break
        streak += 1
        d = d - timedelta(days=1)
    return streak


def get_ytd_stats() -> Dict[str, Any]:
    """
    YTD: Jan 1 through today. Missing Power List day = LOSS.
    Returns: { "win_count", "total_days", "completion_rate_pct" }
    """
    today = date.today()
    start = date(today.year, 1, 1)
    total_days = (today - start).days + 1
    data = load_data()
    pl = data.get("power_list") or {}
    days = pl.get("days") or {}
    win_count = 0
    for i in range(total_days):
        d = start + timedelta(days=i)
        d_str = str(d)
        entry = days.get(d_str)
        if entry and entry.get("locked"):
            if compute_power_result(entry, True) == "WIN":
                win_count += 1
        # else: missing = LOSS, no increment
    rate = round(100.0 * win_count / total_days, 1) if total_days else 0
    return {"win_count": win_count, "total_days": total_days, "completion_rate_pct": rate}


def get_last_7_win_rate() -> Optional[float]:
    """Win rate (0-100) over last 7 days. Only days with Power List count. None if none."""
    today = date.today()
    data = load_data()
    pl = data.get("power_list") or {}
    days = pl.get("days") or {}
    wins = 0
    count = 0
    for i in range(7):
        d = today - timedelta(days=i)
        d_str = str(d)
        entry = days.get(d_str)
        if entry and entry.get("locked"):
            count += 1
            if compute_power_result(entry, d < today) == "WIN":
                wins += 1
    if count == 0:
        return None
    return round(100.0 * wins / count, 1)


def duplicate_power_day(from_date: date, to_date: date) -> bool:
    """Copy locked power list from one day to another as new unlocked entries (user can edit then lock)."""
    src = get_power_day(from_date)
    if not src or not src.get("locked"):
        return False
    items = src.get("items") or []
    if len(items) != 5:
        return False
    new_items = []
    for item in items:
        new_items.append({
            "id": str(uuid4()),
            "text": item.get("text", ""),
            "completed": False,
            "completed_at": None,
            "habit_formed": False,
        })
    set_power_day(to_date, {"locked": False, "items": new_items, "result": None})
    return True
