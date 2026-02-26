import json
import uuid
from pathlib import Path
from datetime import date, datetime

DATA_FILE = Path(__file__).parent / "data.json"

# Stable id for the built-in "Unassigned" group so it survives migrations.
DEFAULT_UNASSIGNED_GROUP_ID = "00000000-0000-0000-0000-000000000000"
DEFAULT_UNASSIGNED_GROUP_NAME = "Unassigned"


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _default_repeat():
    return {
        "type": "daily",
        "days_of_week": [],
        "day_of_month": None,
    }


def _migrate_data(data: dict) -> dict:
    """
    Ensure tasks and habits have the fields expected by the app.
    This function is idempotent and safe to run on every load.
    """
    changed = False

    if "date" not in data:
        data["date"] = ""
        changed = True
    if "tasks" not in data:
        data["tasks"] = []
        changed = True
    if "habits" not in data:
        data["habits"] = []
        changed = True
    if "daily_scores" not in data or not isinstance(data.get("daily_scores"), dict):
        data["daily_scores"] = {}
        changed = True
    if "daily_stats" not in data or not isinstance(data.get("daily_stats"), dict):
        data["daily_stats"] = {}
        changed = True
    if "power_list" not in data or not isinstance(data.get("power_list"), dict):
        data["power_list"] = {"days": {}}
        changed = True
    pl = data["power_list"]
    if "days" not in pl or not isinstance(pl.get("days"), dict):
        pl["days"] = {}
        changed = True

    # ----- UI (right panel widgets + notes) -----
    if "ui" not in data or not isinstance(data.get("ui"), dict):
        data["ui"] = {}
        changed = True
    ui = data["ui"]
    if "right_panel_widgets" not in ui or not isinstance(ui.get("right_panel_widgets"), list):
        ui["right_panel_widgets"] = ["daily_score", "monthly_progress", "power_list", "notes", "legend"]
        changed = True
    if "hidden_widgets" not in ui or not isinstance(ui.get("hidden_widgets"), list):
        ui["hidden_widgets"] = []
        changed = True
    if "notes" not in ui or not isinstance(ui.get("notes"), dict):
        ui["notes"] = {"content": ""}
        changed = True
    if "content" not in ui.get("notes", {}):
        ui.setdefault("notes", {})["content"] = ui.get("notes", {}).get("content", "") or ""
        changed = True
    # Normalise daily_scores to { "base": int, "total": float } (legacy may be int)
    for k, v in list(data.get("daily_scores", {}).items()):
        if not isinstance(v, dict):
            try:
                num = int(v) if v is not None else 0
            except (TypeError, ValueError):
                num = 0
            data["daily_scores"][k] = {"base": num, "total": float(num)}
            changed = True

    # ----- Groups -----
    groups = data.get("groups")
    if not isinstance(groups, list):
        groups = []
        data["groups"] = groups
        changed = True

    # Normalise existing groups.
    for g in groups:
        if not g.get("id"):
            g["id"] = str(uuid.uuid4())
            changed = True
        if not isinstance(g.get("name"), str):
            g["name"] = "Group"
            changed = True
        # Optional cosmetic fields
        if "icon" not in g:
            g["icon"] = ""
            changed = True
        if "color" not in g:
            g["color"] = ""
            changed = True

    # Ensure there is always an "Unassigned" group entry.
    if not any(
        g.get("id") == DEFAULT_UNASSIGNED_GROUP_ID
        or g.get("name") == DEFAULT_UNASSIGNED_GROUP_NAME
        for g in groups
    ):
        groups.append(
            {
                "id": DEFAULT_UNASSIGNED_GROUP_ID,
                "name": DEFAULT_UNASSIGNED_GROUP_NAME,
                "icon": "",
                "color": "",
            }
        )
        changed = True

    # ----- Tasks -----
    for t in data.get("tasks", []):
        # Stable UUID
        if not t.get("id"):
            t["id"] = str(uuid.uuid4())
            changed = True

        # Impact default
        if t.get("impact") not in ("normal", "high"):
            t["impact"] = "normal"
            changed = True

        # Repeat configuration (default daily for new/legacy tasks)
        repeat = t.get("repeat")
        if not isinstance(repeat, dict):
            repeat = _default_repeat()
            t["repeat"] = repeat
            changed = True
        else:
            r_type = repeat.get("type") or "daily"
            if r_type not in ("none", "daily", "weekly", "monthly", "days_of_week"):
                r_type = "daily"
            repeat["type"] = r_type

            if not isinstance(repeat.get("days_of_week"), list):
                repeat["days_of_week"] = []
            # Normalise ints 0–6
            repeat["days_of_week"] = [
                int(d) for d in repeat["days_of_week"]
                if isinstance(d, int) or (isinstance(d, str) and d.isdigit())
            ]
            repeat["days_of_week"] = [
                d for d in repeat["days_of_week"] if 0 <= d <= 6
            ]

            dom = repeat.get("day_of_month")
            if isinstance(dom, str) and dom.isdigit():
                dom = int(dom)
            if isinstance(dom, int) and 1 <= dom <= 31:
                repeat["day_of_month"] = dom
            else:
                repeat["day_of_month"] = None

        # sort_order for drag reorder (within group)
        if not isinstance(t.get("sort_order"), (int, float)):
            t["sort_order"] = 0
            changed = True
        t["sort_order"] = int(t["sort_order"])

        # goal_period + days_of_week (0=Mon .. 6=Sun); migrate from repeat
        if "goal_period" not in t or t.get("goal_period") not in ("daily", "weekly", "monthly", "quarterly", "yearly"):
            r_type = (t.get("repeat") or {}).get("type", "daily")
            if r_type in ("none", "daily"):
                t["goal_period"] = "daily"
            elif r_type == "weekly":
                t["goal_period"] = "weekly"
            elif r_type == "monthly":
                t["goal_period"] = "monthly"
            else:
                t["goal_period"] = "daily"
            changed = True
        if "days_of_week" not in t or not isinstance(t.get("days_of_week"), list):
            old_dow = (t.get("repeat") or {}).get("days_of_week") or []
            # Old spec: 0=Sun, 1=Mon, ... 6=Sat -> New: 0=Mon, ..., 6=Sun
            new_dow = [(int(d) + 6) % 7 for d in old_dow if isinstance(d, (int, str)) and (isinstance(d, int) or str(d).isdigit())]
            new_dow = [x for x in new_dow if 0 <= x <= 6]
            if not new_dow:
                new_dow = [0, 1, 2, 3, 4, 5, 6]
            t["days_of_week"] = sorted(set(new_dow))
            changed = True
        else:
            t["days_of_week"] = [int(x) for x in t["days_of_week"] if isinstance(x, (int, str)) and (isinstance(x, int) or str(x).isdigit()) and 0 <= int(x) <= 6]
            if not t["days_of_week"]:
                t["days_of_week"] = [0, 1, 2, 3, 4, 5, 6]
                changed = True

        # Icon and grouping
        if not isinstance(t.get("icon"), str) or not t.get("icon"):
            t["icon"] = "•"
            changed = True

        if "group_id" not in t or t["group_id"] is None or t["group_id"] == "":
            t["group_id"] = DEFAULT_UNASSIGNED_GROUP_ID
            changed = True
        else:
            # Normalise to string; treat "null" as Unassigned.
            if not isinstance(t["group_id"], str):
                t["group_id"] = str(t["group_id"])
                changed = True
            if t["group_id"].lower() == "null":
                t["group_id"] = DEFAULT_UNASSIGNED_GROUP_ID
                changed = True

        # Skips tracked as explicit dates
        if not isinstance(t.get("skipped_dates"), list):
            t["skipped_dates"] = []
            changed = True

        # Quantitative progress model
        if not isinstance(t.get("goal"), (int, float)) or t.get("goal") is None:
            t["goal"] = 1
            changed = True
        if t["goal"] <= 0:
            t["goal"] = 1
            changed = True

        if not isinstance(t.get("progress"), (int, float)):
            # Backward compatibility: treat old boolean completed flag as full progress
            if t.get("completed"):
                t["progress"] = t["goal"]
            else:
                t["progress"] = 0
            changed = True

        if not isinstance(t.get("step_size"), (int, float)) or t["step_size"] is None:
            t["step_size"] = 1
            changed = True
        if t["step_size"] <= 0:
            t["step_size"] = 1
            changed = True

        # History map of date -> {completed, progress, skipped}
        history = t.get("history")
        if not isinstance(history, dict):
            history = {}
            t["history"] = history
            changed = True
        else:
            # Normalise individual history entries.
            for day_key, value in list(history.items()):
                entry = value
                if not isinstance(entry, dict):
                    entry = {"completed": bool(entry), "progress": 0, "skipped": False}
                    history[day_key] = entry
                    changed = True
                else:
                    if "progress" not in entry:
                        entry["progress"] = 0
                        changed = True
                    if "completed" not in entry:
                        # Infer completion from progress vs goal.
                        entry["completed"] = bool(
                            entry.get("progress", 0) >= t.get("goal", 1)
                        )
                        changed = True
                    if "skipped" not in entry:
                        entry["skipped"] = day_key in t.get("skipped_dates", [])
                        changed = True

        # Keep a derived "completed" flag for today's date so older code still works.
        # It will be kept in sync elsewhere based on goal/progress.
        if t.get("progress", 0) >= t.get("goal", 1):
            t["completed"] = True
        else:
            # If the key is missing we leave it unset; callers should use `.get`.
            if "completed" not in t:
                t["completed"] = False

        # Timestamps
        created = t.get("created_at")
        if not created:
            # Prefer stored day if present, otherwise "now"
            base = data.get("date") or str(date.today())
            t["created_at"] = base if "T" in base else f"{base}T00:00:00"
            changed = True

        if not t.get("updated_at"):
            t["updated_at"] = t["created_at"]
            changed = True

        # Lifecycle window: start_date, end_date (task only exists between these dates)
        if "start_date" not in t:
            history = t.get("history") or {}
            if history:
                try:
                    earliest = min(d for d in history.keys() if len(d) == 10)
                except ValueError:
                    earliest = str(date.today())
            else:
                earliest = str(date.today())
            t["start_date"] = earliest
            changed = True
        if not isinstance(t.get("start_date"), str) or len(t["start_date"]) != 10:
            t["start_date"] = str(date.today())
            changed = True
        if "end_date" not in t:
            t["end_date"] = None
            changed = True
        if t.get("end_date") is not None and (not isinstance(t["end_date"], str) or len(t["end_date"]) != 10):
            t["end_date"] = None
            changed = True

    if changed:
        save_data(data)
    return data


def load_data():
    if not DATA_FILE.exists():
        data = {"date": "", "tasks": [], "habits": []}
        return _migrate_data(data)
    with open(DATA_FILE, "r") as f:
        data = json.load(f)
    return _migrate_data(data)


def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


def ensure_today(data):
    """
    Ensure data is migrated and roll daily state forward.

    - One-off tasks (repeat.type == \"none\") keep their completion status.
    - Repeating tasks (any other type) are reset to incomplete on a new day.
    - Habits still reset daily.
    """
    data = _migrate_data(data)
    today_str = str(date.today())
    previous_date = data.get("date") or ""

    # When the stored date changes, snapshot history and reset per-task
    # progress/completion according to repeat rules.
    if previous_date and previous_date != today_str:
        for t in data.get("tasks", []):
            history = t.get("history") or {}
            # Persist previous day's final state if not already recorded
            if previous_date not in history:
                skipped_prev = previous_date in (t.get("skipped_dates") or [])
                history[previous_date] = {
                    "completed": bool(t.get("progress", 0) >= t.get("goal", 1)),
                    "progress": t.get("progress", 0),
                    "skipped": skipped_prev,
                }
                t["history"] = history

            repeat = (t.get("repeat") or {}).get("type", "none")

            # By default, progress/completion for repeating tasks is reset
            # when the day rolls over. One-off tasks keep their progress.
            if repeat != "none":
                t["progress"] = 0
                t["completed"] = False
                t["updated_at"] = _now_iso()

        # Habits still reset daily.
        for h in data.get("habits", []):
            if h.get("completed"):
                h["completed"] = False

    data["date"] = today_str
    save_data(data)
    return data