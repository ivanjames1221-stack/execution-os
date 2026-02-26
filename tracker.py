from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from storage import load_data, save_data, ensure_today, DEFAULT_UNASSIGNED_GROUP_ID


# ----------------------
# Internal helpers
# ----------------------

def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _find_task_by_id(tasks: List[Dict[str, Any]], task_id: str) -> Optional[Dict[str, Any]]:
    for t in tasks:
        if t.get("id") == task_id:
            return t
    return None


def _find_task_by_name(tasks: List[Dict[str, Any]], name: str) -> Optional[Dict[str, Any]]:
    name_lower = name.lower()
    for t in tasks:
        if t.get("name", "").lower() == name_lower:
            return t
    return None


def _get_goal(task: Dict[str, Any]) -> float:
    goal = task.get("goal") or 1
    try:
        goal = float(goal)
    except (TypeError, ValueError):
        goal = 1.0
    return max(goal, 1.0)


def _is_task_scheduled_for_date(task: Dict[str, Any], day: date) -> bool:
    """
    Whether this task is considered active for the given day.
    Uses goal_period + days_of_week (0=Mon .. 6=Sun). If days_of_week is empty => all days.
    Falls back to legacy repeat if goal_period/days_of_week not set.
    """
    days = task.get("days_of_week")
    if isinstance(days, list) and len(days) > 0:
        # New model: only show on selected weekdays (0=Mon, 6=Sun)
        return day.weekday() in [int(x) for x in days if isinstance(x, (int, str)) and (isinstance(x, int) or str(x).isdigit()) and 0 <= int(x) <= 6]
    # Legacy or "all days"
    repeat = task.get("repeat") or {}
    r_type = repeat.get("type", "none")
    if r_type == "days_of_week":
        old_days = repeat.get("days_of_week") or []
        if not old_days:
            return True
        # Old 0=Sun -> weekday 6; old 1=Mon -> 0; ... old 6=Sat -> 5
        weekday_spec = (day.weekday() + 1) % 7  # convert to Sun=0 for old spec
        return weekday_spec in [int(d) for d in old_days if isinstance(d, (int, str)) and (isinstance(d, int) or str(d).isdigit()) and 0 <= int(d) <= 6]
    return True


def is_active_on_date(task: Dict[str, Any], day: date) -> bool:
    """
    Task is active on date only if within lifecycle window (start_date..end_date)
    and repeat rule matches. Ensures habits do not appear before creation/start.
    """
    start_date = task.get("start_date")
    if start_date:
        try:
            start_d = datetime.strptime(start_date, "%Y-%m-%d").date()
            if day < start_d:
                return False
        except (TypeError, ValueError):
            pass
    end_date = task.get("end_date")
    if end_date:
        try:
            end_d = datetime.strptime(end_date, "%Y-%m-%d").date()
            if day > end_d:
                return False
        except (TypeError, ValueError):
            pass
    return _is_task_scheduled_for_date(task, day)


def _decorate_tasks_for_today(tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Enrich raw tasks with convenience flags used by the UI/scoring:
    - active_today: based on repeat rules
    - skipped_today: derived from skipped_dates
    - completed: derived from today's progress vs goal
    """
    today = date.today()
    today_str = str(today)
    decorated: List[Dict[str, Any]] = []
    for t in tasks:
        t_copy = dict(t)
        t_copy["goal"] = _get_goal(t_copy)
        progress = t_copy.get("progress", 0) or 0
        try:
            progress = float(progress)
        except (TypeError, ValueError):
            progress = 0.0
        t_copy["progress"] = max(progress, 0.0)

        t_copy["active_today"] = is_active_on_date(t_copy, today)
        skipped_dates = t_copy.get("skipped_dates") or []
        t_copy["skipped_today"] = today_str in skipped_dates

        # Derive completion flag for today from progress/goal.
        t_copy["completed"] = bool(t_copy["progress"] >= t_copy["goal"])

        decorated.append(t_copy)
    return decorated


# ----------------------
# TASKS
# ----------------------


def add_task(
    name: str,
    impact: str = "normal",
    icon: str = "•",
    repeat: Optional[Dict[str, Any]] = None,
    goal: Optional[float] = None,
    step_size: Optional[float] = None,
    group_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    goal_period: Optional[str] = None,
    days_of_week: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """
    Backwards-compatible task creation used by the CLI and web UI.

    The CLI typically only provides name/impact; the web UI can also
    supply icon, repeat configuration, goal, step size, and group_id.
    """
    data = ensure_today(load_data())

    if impact not in ("normal", "high"):
        impact = "normal"

    # Normalise metrics
    if goal is None:
        goal_val = 1.0
    else:
        try:
            goal_val = float(goal)
        except (TypeError, ValueError):
            goal_val = 1.0
    if goal_val <= 0:
        goal_val = 1.0

    if step_size is None:
        step_val = 1.0
    else:
        try:
            step_val = float(step_size)
        except (TypeError, ValueError):
            step_val = 1.0
    if step_val <= 0:
        step_val = 1.0

    # Goal period + days_of_week (0=Mon..6=Sun). From kwargs or derive from repeat.
    goal_period_val = "daily"
    days_of_week_val: List[int] = [0, 1, 2, 3, 4, 5, 6]
    if goal_period and goal_period in ("daily", "weekly", "monthly", "quarterly", "yearly"):
        goal_period_val = goal_period
    if days_of_week is not None and isinstance(days_of_week, list):
        if len(days_of_week) > 0:
            days_of_week_val = sorted(set(int(x) for x in days_of_week if isinstance(x, (int, str)) and (isinstance(x, int) or str(x).isdigit()) and 0 <= int(x) <= 6))
            if not days_of_week_val:
                days_of_week_val = [0, 1, 2, 3, 4, 5, 6]
        # else keep all days

    # Normalise repeat payload for legacy repeat field; derive goal_period/days if not from kwargs
    if not isinstance(repeat, dict):
        repeat_cfg: Dict[str, Any] = {
            "type": "daily",
            "days_of_week": [],
            "day_of_month": None,
        }
    else:
        r_type = repeat.get("type") or "daily"
        days = repeat.get("days_of_week") or []
        dom = repeat.get("day_of_month")
        if r_type not in ("none", "daily", "weekly", "monthly", "days_of_week"):
            r_type = "daily"
        cleaned_days: List[int] = []
        for d in days:
            if isinstance(d, str) and d.isdigit():
                d = int(d)
            if isinstance(d, int) and 0 <= d <= 6:
                cleaned_days.append(d)
        if isinstance(dom, str) and dom.isdigit():
            dom = int(dom)
        if not (isinstance(dom, int) and 1 <= dom <= 31):
            dom = None
        repeat_cfg = {
            "type": r_type,
            "days_of_week": cleaned_days if r_type == "days_of_week" else [],
            "day_of_month": dom if r_type == "monthly" else None,
        }
        # If goal_period/days_of_week were not passed from new form, derive from repeat
        if not goal_period or goal_period not in ("daily", "weekly", "monthly", "quarterly", "yearly"):
            goal_period_val = "daily" if r_type in ("none", "daily") else ("weekly" if r_type == "weekly" else ("monthly" if r_type == "monthly" else "daily"))
        if days_of_week is None or (isinstance(days_of_week, list) and len(days_of_week) == 0 and repeat_cfg.get("days_of_week")):
            if cleaned_days:
                days_of_week_val = sorted(set((int(d) + 6) % 7 for d in cleaned_days))
            else:
                days_of_week_val = [0, 1, 2, 3, 4, 5, 6]

    today_str = str(date.today())
    if not start_date or (isinstance(start_date, str) and len(start_date) != 10):
        start_date = today_str
    if end_date is not None and (not isinstance(end_date, str) or len(end_date) != 10):
        end_date = None

    existing_orders = [t.get("sort_order", 0) for t in data["tasks"] if isinstance(t.get("sort_order"), (int, float))]
    sort_order_val = max(existing_orders, default=-1) + 1

    task = {
        "name": name,
        "icon": icon or "•",
        "completed": False,
        "impact": impact,
        "repeat": repeat_cfg,
        "goal_period": goal_period_val,
        "days_of_week": days_of_week_val,
        "goal": goal_val,
        "progress": 0.0,
        "step_size": step_val,
        "group_id": group_id,
        "sort_order": sort_order_val,
        "skipped_dates": [],
        "history": {},
        "start_date": start_date,
        "end_date": end_date,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    data["tasks"].append(task)
    # Migration will normalise id and other fields on next load/ensure_today.
    _update_daily_score_for_today(data)
    save_data(data)
    return task


def complete_task(name: str) -> bool:
    """
    CLI-friendly completion by name (kept for backwards compatibility).
    """
    data = ensure_today(load_data())
    task = _find_task_by_name(data["tasks"], name)
    if not task:
        return False
    if not task.get("completed"):
        task["completed"] = True
        task["updated_at"] = _now_iso()
        save_data(data)
    return True


def complete_task_by_id(task_id: str) -> bool:
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False
    if not task.get("completed"):
        goal = _get_goal(task)
        task["progress"] = goal
        task["completed"] = True
        task["updated_at"] = _now_iso()
        _update_today_history(task)
        _update_daily_score_for_today(data)
        save_data(data)
    return True


def uncomplete_task_by_id(task_id: str) -> bool:
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False
    if task.get("completed"):
        step = task.get("step_size") or 1
        try:
            step = float(step)
        except (TypeError, ValueError):
            step = 1.0
        progress = task.get("progress", 0) or 0
        try:
            progress = float(progress)
        except (TypeError, ValueError):
            progress = 0.0
        task["progress"] = max(0.0, progress - step)
        task["completed"] = bool(task["progress"] >= _get_goal(task))
        task["updated_at"] = _now_iso()
        _update_today_history(task)
        _update_daily_score_for_today(data)
        save_data(data)
    return True


def remove_task(name: str) -> bool:
    """
    CLI-friendly delete by name (kept for backwards compatibility).
    """
    data = ensure_today(load_data())
    original_count = len(data["tasks"])
    data["tasks"] = [
        t for t in data["tasks"]
        if t.get("name", "").lower() != name.lower()
    ]
    if len(data["tasks"]) < original_count:
        save_data(data)
        return True
    return False


def delete_task_by_id(task_id: str) -> bool:
    data = ensure_today(load_data())
    original_count = len(data["tasks"])
    data["tasks"] = [t for t in data["tasks"] if t.get("id") != task_id]
    if len(data["tasks"]) < original_count:
        _update_daily_score_for_today(data)
        save_data(data)
        return True
    return False


def set_task_impact(task_id: str, impact: str) -> bool:
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False
    if impact not in ("normal", "high"):
        impact = "normal"
    if task.get("impact") != impact:
        task["impact"] = impact
        task["updated_at"] = _now_iso()
        _update_daily_score_for_today(data)
        save_data(data)
    return True


def skip_task_today(task_id: str) -> bool:
    """
    Original "skip for today" behaviour (idempotent add) kept for
    backwards compatibility with older routes.
    """
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False
    today_str = str(date.today())
    skipped_dates = task.get("skipped_dates") or []
    if today_str not in skipped_dates:
        skipped_dates.append(today_str)
        task["skipped_dates"] = skipped_dates
        task["updated_at"] = _now_iso()
        save_data(data)
    return True


def toggle_skip_today(task_id: str) -> bool:
    """
    Toggle today's skip flag on a task.
    """
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False
    today_str = str(date.today())
    skipped_dates = task.get("skipped_dates") or []
    if today_str in skipped_dates:
        skipped_dates = [d for d in skipped_dates if d != today_str]
    else:
        skipped_dates.append(today_str)
    task["skipped_dates"] = skipped_dates
    task["updated_at"] = _now_iso()
    _update_today_history(task)
    _update_daily_score_for_today(data)
    save_data(data)
    return True


def set_task_repeat(
    task_id: str,
    repeat_type: str,
    days_of_week: Optional[List[int]] = None,
    day_of_month: Optional[int] = None,
) -> bool:
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False

    if repeat_type not in ("none", "daily", "weekly", "monthly", "days_of_week"):
        repeat_type = "none"

    repeat = task.get("repeat") or {}
    repeat["type"] = repeat_type

    if repeat_type == "days_of_week":
        days_of_week = days_of_week or []
        cleaned = []
        for d in days_of_week:
            if isinstance(d, str) and d.isdigit():
                d = int(d)
            if isinstance(d, int) and 0 <= d <= 6:
                cleaned.append(d)
        repeat["days_of_week"] = cleaned
        repeat["day_of_month"] = None
    elif repeat_type == "monthly":
        if isinstance(day_of_month, str) and day_of_month.isdigit():
            day_of_month = int(day_of_month)
        if isinstance(day_of_month, int) and 1 <= day_of_month <= 31:
            repeat["day_of_month"] = day_of_month
        else:
            repeat["day_of_month"] = None
        repeat["days_of_week"] = []
    else:
        repeat["days_of_week"] = []
        repeat["day_of_month"] = None

    task["repeat"] = repeat
    task["updated_at"] = _now_iso()
    _update_daily_score_for_today(data)
    save_data(data)
    return True


def reorder_tasks(group_id: str, ordered_ids: List[str]) -> bool:
    """Set sort_order for tasks in group_id to match order in ordered_ids. Does not change group membership."""
    data = ensure_today(load_data())
    id_to_order = {tid: i for i, tid in enumerate(ordered_ids)}
    for t in data["tasks"]:
        if t.get("group_id") != group_id:
            continue
        tid = t.get("id")
        if tid in id_to_order:
            t["sort_order"] = id_to_order[tid]
            t["updated_at"] = _now_iso()
    save_data(data)
    return True


def set_task_goal_period_and_days(task_id: str, goal_period: str, days_of_week: Optional[List[int]] = None) -> bool:
    """Set goal_period and days_of_week (0=Mon .. 6=Sun). Empty days_of_week = all days."""
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False
    if goal_period not in ("daily", "weekly", "monthly", "quarterly", "yearly"):
        goal_period = "daily"
    task["goal_period"] = goal_period
    cleaned = []
    if days_of_week:
        for d in days_of_week:
            if isinstance(d, str) and d.isdigit():
                d = int(d)
            if isinstance(d, int) and 0 <= d <= 6:
                cleaned.append(d)
    task["days_of_week"] = sorted(set(cleaned)) if cleaned else [0, 1, 2, 3, 4, 5, 6]
    task["updated_at"] = _now_iso()
    save_data(data)
    return True


def set_task_lifecycle(
    task_id: str,
    start_date: str,
    end_date: Optional[str] = None,
) -> bool:
    """Set task start_date and end_date (end_date None = no end). Recalculates daily aggregates."""
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False
    if not start_date or len(start_date) != 10:
        return False
    try:
        datetime.strptime(start_date, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return False
    if end_date is not None and end_date != "":
        try:
            end_d = datetime.strptime(end_date, "%Y-%m-%d").date()
            start_d = datetime.strptime(start_date, "%Y-%m-%d").date()
            if end_d < start_d:
                end_date = None
        except (TypeError, ValueError):
            end_date = None
    else:
        end_date = None
    task["start_date"] = start_date
    task["end_date"] = end_date
    task["updated_at"] = _now_iso()
    _update_daily_score_for_today(data)
    save_data(data)
    return True


def _update_today_history(task: Dict[str, Any]) -> None:
    """
    Mirror the current day's progress/completion into the task's history
    entry for today. This is used when incrementing/decrementing so that
    /history has up-to-date information without waiting for a day roll.
    """
    today_str = str(date.today())
    history = task.get("history") or {}
    goal = _get_goal(task)
    progress = task.get("progress", 0) or 0
    try:
        progress = float(progress)
    except (TypeError, ValueError):
        progress = 0.0
    completed = bool(progress >= goal)
    skipped = today_str in (task.get("skipped_dates") or [])
    history[today_str] = {
        "completed": completed,
        "progress": progress,
        "skipped": skipped,
    }
    task["history"] = history


def increment_task(task_id: str) -> bool:
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False
    goal = _get_goal(task)
    step = task.get("step_size") or 1
    try:
        step = float(step)
    except (TypeError, ValueError):
        step = 1.0
    if step <= 0:
        step = 1.0
    progress = task.get("progress", 0) or 0
    try:
        progress = float(progress)
    except (TypeError, ValueError):
        progress = 0.0

    progress = min(goal, progress + step)
    task["progress"] = progress
    task["completed"] = bool(progress >= goal)
    task["updated_at"] = _now_iso()
    _update_today_history(task)
    _update_daily_score_for_today(data)
    save_data(data)
    return True


def decrement_task(task_id: str) -> bool:
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False
    goal = _get_goal(task)
    step = task.get("step_size") or 1
    try:
        step = float(step)
    except (TypeError, ValueError):
        step = 1.0
    if step <= 0:
        step = 1.0
    progress = task.get("progress", 0) or 0
    try:
        progress = float(progress)
    except (TypeError, ValueError):
        progress = 0.0

    progress = max(0.0, progress - step)
    task["progress"] = progress
    task["completed"] = bool(progress >= goal)
    task["updated_at"] = _now_iso()
    _update_today_history(task)
    _update_daily_score_for_today(data)
    save_data(data)
    return True


def set_task_metrics(task_id: str, goal: Optional[float], step_size: Optional[float]) -> bool:
    data = ensure_today(load_data())
    task = _find_task_by_id(data["tasks"], task_id)
    if not task:
        return False

    if goal is not None:
        try:
            goal_val = float(goal)
        except (TypeError, ValueError):
            goal_val = _get_goal(task)
        if goal_val > 0:
            task["goal"] = goal_val

    if step_size is not None:
        try:
            step_val = float(step_size)
        except (TypeError, ValueError):
            step_val = task.get("step_size") or 1
        if step_val > 0:
            task["step_size"] = step_val

    # Recompute completion with the new goal.
    goal_now = _get_goal(task)
    progress = task.get("progress", 0) or 0
    try:
        progress = float(progress)
    except (TypeError, ValueError):
        progress = 0.0
    task["completed"] = bool(progress >= goal_now)
    task["updated_at"] = _now_iso()
    _update_today_history(task)
    _update_daily_score_for_today(data)
    save_data(data)
    return True


def get_task_rows_for_date(data: Dict[str, Any], date_str: str) -> List[Dict[str, Any]]:
    """
    Build a list of task rows for scoring for the given date.
    Each row has: active, skipped, progress, goal, impact.
    """
    try:
        day = datetime.strptime(date_str, "%Y-%m-%d").date()
    except Exception:
        day = date.today()
        date_str = str(day)

    today_str = str(date.today())
    rows = []
    for t in data.get("tasks", []):
        if not is_active_on_date(t, day):
            continue
        if date_str == today_str:
            progress = t.get("progress", 0) or 0
            try:
                progress = float(progress)
            except (TypeError, ValueError):
                progress = 0.0
            skipped = date_str in (t.get("skipped_dates") or [])
        else:
            entry = (t.get("history") or {}).get(date_str, {})
            progress = entry.get("progress", 0) or 0
            try:
                progress = float(progress)
            except (TypeError, ValueError):
                progress = 0.0
            skipped = entry.get("skipped", False) or date_str in (t.get("skipped_dates") or [])
        rows.append({
            "active": True,
            "skipped": skipped,
            "progress": progress,
            "goal": _get_goal(t),
            "impact": t.get("impact", "normal"),
        })
    return rows


def _update_daily_score_for_today(data: Dict[str, Any]) -> None:
    """
    Recompute today's score and stats, persist into data['daily_scores'] and data['daily_stats'].
    daily_scores[date] = {"base": int 0-100, "total": float (may exceed 100)}.
    """
    from scoring import score_day_from_rows

    today_str = str(date.today())
    rows = get_task_rows_for_date(data, today_str)
    base_score, total_score, stats = score_day_from_rows(rows)
    scores = data.get("daily_scores") or {}
    scores[today_str] = {"base": base_score, "total": total_score}
    data["daily_scores"] = scores
    stats_store = data.get("daily_stats") or {}
    stats_store[today_str] = stats
    data["daily_stats"] = stats_store


def get_incomplete_tasks():
    data = ensure_today(load_data())
    return [t for t in data["tasks"] if not t.get("completed")]


# ----------------------
# GROUPS
# ----------------------


def get_groups() -> List[Dict[str, Any]]:
    data = ensure_today(load_data())
    return data.get("groups", [])


def create_group(name: str, icon: str = "", color: str = "") -> Dict[str, Any]:
    data = ensure_today(load_data())
    groups = data.get("groups", [])
    group = {
        "id": str(uuid4()),
        "name": name.strip() or "Group",
        "icon": icon or "",
        "color": color or "",
    }
    groups.append(group)
    data["groups"] = groups
    save_data(data)
    return group


def rename_group(group_id: str, name: str) -> bool:
    data = ensure_today(load_data())
    groups = data.get("groups", [])
    renamed = False
    for g in groups:
        if g.get("id") == group_id:
            g["name"] = name.strip() or g.get("name", "Group")
            renamed = True
            break
    if renamed:
        data["groups"] = groups
        save_data(data)
    return renamed


def delete_group(group_id: str) -> bool:
    if group_id == DEFAULT_UNASSIGNED_GROUP_ID:
        return False
    data = ensure_today(load_data())
    groups = data.get("groups", [])
    remaining = [g for g in groups if g.get("id") != group_id]
    if len(remaining) == len(groups):
        return False
    data["groups"] = remaining
    for t in data.get("tasks", []):
        if t.get("group_id") == group_id:
            t["group_id"] = DEFAULT_UNASSIGNED_GROUP_ID
    save_data(data)
    return True


def set_task_group(task_id: str, group_id: str) -> bool:
    """Set a task's group. Use DEFAULT_UNASSIGNED_GROUP_ID for Unassigned."""
    if group_id in ("", "null", None):
        group_id = DEFAULT_UNASSIGNED_GROUP_ID
    data = ensure_today(load_data())
    group_ids = {g.get("id") for g in data.get("groups", []) if g.get("id")}
    if group_id not in group_ids:
        return False
    task = _find_task_by_id(data.get("tasks", []), task_id)
    if not task:
        return False
    task["group_id"] = group_id
    task["updated_at"] = _now_iso()
    save_data(data)
    return True


# ----------------------
# HABITS
# ----------------------

def add_habit(name):
    data = ensure_today(load_data())
    for h in data["habits"]:
        if h["name"].lower() == name.lower():
            return
    data["habits"].append({
        "name": name,
        "completed": False,
        "streak": 0
    })
    save_data(data)


def complete_habit(name):
    data = ensure_today(load_data())
    for h in data["habits"]:
        if h["name"].lower() == name.lower():
            if not h["completed"]:
                h["completed"] = True
                h["streak"] += 1
            save_data(data)
            return True
    return False


def get_summary():
    """
    Return today-aware data including decorated tasks
    with active_today and skipped_today flags.
    """
    data = ensure_today(load_data())
    data["tasks"] = _decorate_tasks_for_today(data.get("tasks", []))
    return data