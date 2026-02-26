"""
Daily score out of 100 with weighted priorities.
Normal weight = 1.0, High weight = 1.5.
Skipped tasks are excluded from both numerator and denominator.
"""

from datetime import date


def _get_goal(task) -> float:
    goal = task.get("goal") or 1
    try:
        goal = float(goal)
    except (TypeError, ValueError):
        goal = 1.0
    return max(goal, 1.0)


def score_day_from_rows(rows):
    """
    Compute daily base score (0-100), total score (can exceed 100 for extra credit), and stats.

    Each row is a dict: active (bool), skipped (bool), progress (float), goal (float), impact ("normal"|"high").
    Base caps contribution at goal; total allows over-goal (extra credit).
    Returns (base_score, total_score, stats_dict).
    """
    included = [r for r in rows if r.get("active") and not r.get("skipped")]
    n = sum(1 for r in included if r.get("impact") != "high")
    h = sum(1 for r in included if r.get("impact") == "high")
    total_weight = n * 1.0 + h * 1.5

    active_count = len(included)
    skipped_count = sum(1 for r in rows if r.get("active") and r.get("skipped"))
    completed_count = 0
    missed_high_count = 0
    high_completed_count = 0

    if total_weight == 0:
        return (
            0,
            0.0,
            {
                "active_count": active_count,
                "completed_count": 0,
                "skipped_count": skipped_count,
                "missed_high_count": 0,
                "high_completed_count": 0,
                "total_weight": 0.0,
            },
        )

    base_pts = 100.0 / total_weight
    normal_pts = 1.0 * base_pts
    high_pts = 1.5 * base_pts
    earned_base = 0.0
    earned_total = 0.0

    for r in included:
        progress = float(r.get("progress") or 0)
        goal = float(r.get("goal") or 1)
        if goal <= 0:
            goal = 1.0
        ratio_capped = min(1.0, progress / goal)
        ratio_actual = progress / goal
        pts = high_pts if r.get("impact") == "high" else normal_pts
        earned_base += ratio_capped * pts
        earned_total += ratio_actual * pts
        if progress >= goal:
            completed_count += 1
            if r.get("impact") == "high":
                high_completed_count += 1
        elif r.get("impact") == "high":
            missed_high_count += 1

    base_score = min(100, round(earned_base))
    total_score = round(earned_total, 1)
    stats = {
        "active_count": active_count,
        "completed_count": completed_count,
        "skipped_count": skipped_count,
        "missed_high_count": missed_high_count,
        "high_completed_count": high_completed_count,
        "total_weight": total_weight,
    }
    return (base_score, total_score, stats)


def score_day(data):
    """
    Compute today's base score (0-100), total score (may exceed 100), and stats.

    Expects data["tasks"] with active_today, skipped_today, progress, goal, impact.
    Returns (base_score_int, total_score_float, stats_dict).
    """
    today_str = str(date.today())
    rows = []
    for t in data.get("tasks", []):
        if not t.get("active_today"):
            continue
        rows.append({
            "active": True,
            "skipped": t.get("skipped_today") or (today_str in (t.get("skipped_dates") or [])),
            "progress": t.get("progress", 0) or 0,
            "goal": _get_goal(t),
            "impact": t.get("impact", "normal"),
        })
    return score_day_from_rows(rows)
