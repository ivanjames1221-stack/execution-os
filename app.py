import calendar as cal_mod
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, render_template, render_template_string, request, redirect, url_for, jsonify, flash
from tracker import (
    add_task,
    complete_task_by_id,
    uncomplete_task_by_id,
    delete_task_by_id,
    toggle_skip_today,
    set_task_impact,
    set_task_repeat,
    set_task_goal_period_and_days,
    set_task_group,
    set_task_lifecycle,
    increment_task,
    decrement_task,
    set_task_metrics,
    reorder_tasks,
    get_groups,
    create_group,
    rename_group,
    delete_group,
    get_summary,
    get_task_rows_for_date,
)
from scoring import score_day, score_day_from_rows
from power_list import (
    get_power_day,
    set_power_day,
    compute_power_result,
    lock_power_day,
    save_power_day,
    toggle_item_complete,
    set_item_habit_formed,
    get_win_streak,
    get_ytd_stats,
    get_last_7_win_rate,
    duplicate_power_day,
)

app = Flask(__name__)
app.secret_key = "power-list-setup-flash"

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Execution OS</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600&family=Orbitron:wght@500;600&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg: #020617;
            --bg-elevated: rgba(15, 23, 42, 0.9);
            --accent: #22d3ee;
            --accent-soft: rgba(34, 211, 238, 0.15);
            --accent-strong: #38bdf8;
            --danger: #fb7185;
            --warning: #facc15;
            --success: #4ade80;
            --text: #e5e7eb;
            --muted: #6b7280;
            --border: rgba(148, 163, 184, 0.3);
            --shadow-soft: 0 24px 80px rgba(15, 23, 42, 0.9);
            --radius-lg: 18px;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            min-height: 100vh;
            font-family: "Space Grotesk", system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            background:
                radial-gradient(circle at top left, rgba(56, 189, 248, 0.18), transparent 55%),
                radial-gradient(circle at bottom right, rgba(129, 140, 248, 0.25), transparent 55%),
                var(--bg);
            color: var(--text);
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 32px 16px;
        }
        .frame {
            width: 100%;
            max-width: 960px;
            background: linear-gradient(145deg, rgba(15, 23, 42, 0.95), rgba(15, 23, 42, 0.8));
            border-radius: 24px;
            border: 1px solid rgba(148, 163, 184, 0.35);
            box-shadow: var(--shadow-soft);
            overflow: visible;
            backdrop-filter: blur(18px) saturate(140%);
        }
        .frame-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 18px 24px;
            border-bottom: 1px solid rgba(148, 163, 184, 0.18);
            background: radial-gradient(circle at center, rgba(0, 255, 120, 0.08), rgba(0, 0, 0, 0) 60%),
                        radial-gradient(circle at top left, rgba(34, 211, 238, 0.12), transparent 60%);
        }
        .frame-header-left {
            display: flex;
            align-items: center;
            gap: 18px;
        }
        .app-logo {
            width: 48px;
            height: 48px;
            border-radius: 14px;
            overflow: hidden;
            box-shadow: 0 0 0 1px rgba(15, 23, 42, 0.95), 0 0 0 1px rgba(56, 189, 248, 0.5), 0 0 28px rgba(56, 189, 248, 0.5);
            background: radial-gradient(circle at top, rgba(15, 23, 42, 1), rgba(15, 23, 42, 1));
        }
        .app-logo img {
            width: 100%;
            height: 100%;
            display: block;
        }
        .app-title {
            display: flex;
            flex-direction: column;
            gap: 4px;
        }
        .app-title-main {
            font-family: "Orbitron", system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            font-size: 22px;
            font-weight: 600;
            letter-spacing: 0.22em;
            text-transform: uppercase;
            color: #e5f2ff;
        }
        .app-title-sub {
            font-size: 12px;
            color: var(--muted);
            letter-spacing: 0.16em;
            text-transform: uppercase;
        }
        .pill-power-list {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 8px 14px;
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 184, 0.35);
            background: linear-gradient(145deg, rgba(15, 23, 42, 0.98), rgba(30, 41, 59, 0.9));
            color: #e5e7eb;
            font-size: 12px;
            text-decoration: none;
            letter-spacing: 0.06em;
            transition: box-shadow 0.2s ease, transform 0.15s ease;
        }
        .pill-power-list:hover {
            box-shadow: 0 0 16px rgba(148, 163, 184, 0.25);
            transform: scale(1.02);
        }
        .badge-score {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 8px 14px;
            border-radius: 999px;
            border: 1px solid rgba(52, 211, 153, 0.35);
            background: radial-gradient(circle at top, rgba(34, 197, 94, 0.22), transparent 65%);
            font-size: 12px;
        }
        .badge-score-label {
            text-transform: uppercase;
            letter-spacing: 0.16em;
            color: #bbf7d0;
        }
        .badge-score-value {
            font-weight: 600;
            color: #bbf7d0;
        }
        .frame-body {
            display: grid;
            grid-template-columns: 2.1fr 1.2fr;
            gap: 28px;
            padding: 24px;
        }
        @media (max-width: 800px) {
            .frame-body {
                grid-template-columns: 1fr;
            }
        }
        .panel {
            background: radial-gradient(circle at top left, rgba(15, 23, 42, 0.9), rgba(15, 23, 42, 0.96));
            border-radius: var(--radius-lg);
            padding: 18px 18px 16px;
            border: 1px solid var(--border);
            box-shadow: 0 18px 45px rgba(15, 23, 42, 0.85);
            position: relative;
            overflow: visible;
        }
        .panel::before {
            content: "";
            position: absolute;
            inset: 0;
            background: radial-gradient(circle at top left, rgba(34, 211, 238, 0.11), transparent 70%);
            opacity: 0.7;
            pointer-events: none;
        }
        .panel-inner {
            position: relative;
            z-index: 1;
        }
        .panel-header {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            margin-bottom: 14px;
        }
        .panel-title {
            font-size: 15px;
            font-weight: 500;
            letter-spacing: 0.16em;
            text-transform: uppercase;
            color: var(--muted);
        }
        .panel-meta {
            font-size: 12px;
            color: var(--muted);
        }
        .queue-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 14px;
        }
        .queue-left {
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }
        .queue-right {
            display: flex;
            align-items: center;
            gap: 12px;
        }
        .pill {
            display: inline-flex;
            align-items: center;
            padding: 6px 14px;
            border-radius: 999px;
            border: 1px solid rgba(56, 189, 248, 0.5);
            background: linear-gradient(145deg, rgba(15, 23, 42, 0.95), rgba(30, 41, 59, 0.9));
            color: var(--text);
            font-size: 12px;
            box-shadow: 0 0 12px rgba(56, 189, 248, 0.12);
        }
        .pill.pill-title {
            font-weight: 600;
            letter-spacing: 0.08em;
            color: var(--accent-strong);
            border-color: rgba(56, 189, 248, 0.7);
            box-shadow: 0 0 14px rgba(56, 189, 248, 0.2);
        }
        .pill.pill-date {
            color: var(--muted);
            font-size: 11px;
        }
        .pill.pill-counter {
            font-size: 11px;
            color: var(--muted);
        }
        .pill-btn.add-btn {
            width: 40px;
            height: 40px;
            border-radius: 999px;
            border: 1px solid rgba(56, 189, 248, 0.6);
            background: radial-gradient(circle at top left, rgba(15, 23, 42, 0.98), rgba(15, 23, 42, 0.96));
            color: #e0f2fe;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 22px;
            cursor: pointer;
            box-shadow: 0 0 12px rgba(56, 189, 248, 0.25);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        .pill-btn.add-btn:hover {
            transform: scale(1.05);
            box-shadow: 0 0 18px rgba(56, 189, 248, 0.35);
        }
        .pill-btn.add-btn:active {
            transform: scale(0.98);
        }
        form.task-form {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 16px;
        }
        .field {
            flex: 1 1 190px;
            position: relative;
        }
        .field-label {
            position: absolute;
            top: 7px;
            left: 12px;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            color: var(--muted);
        }
        input[name="name"] {
            width: 100%;
            padding: 22px 12px 10px;
            border-radius: 999px;
            border: 1px solid var(--border);
            background: rgba(15, 23, 42, 0.9);
            color: var(--text);
            font-size: 13px;
            outline: none;
            transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease;
        }
        input[name="name"]::placeholder {
            color: rgba(148, 163, 184, 0.7);
        }
        input[name="name"]:focus {
            border-color: var(--accent-strong);
            box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.7), 0 0 32px rgba(56, 189, 248, 0.45);
            background: radial-gradient(circle at top, rgba(8, 47, 73, 0.8), rgba(15, 23, 42, 0.98));
        }
        select[name="impact"] {
            flex: 0 0 150px;
            padding: 12px 14px;
            border-radius: 999px;
            border: 1px solid var(--border);
            background: rgba(15, 23, 42, 0.9);
            color: var(--text);
            font-size: 13px;
            outline: none;
            appearance: none;
            background-image: linear-gradient(45deg, transparent 50%, var(--accent-strong) 50%), linear-gradient(135deg, var(--accent-strong) 50%, transparent 50%);
            background-position: calc(100% - 18px) 11px, calc(100% - 13px) 11px;
            background-size: 6px 6px, 6px 6px;
            background-repeat: no-repeat;
        }
        select[name="impact"]:focus {
            border-color: var(--accent-strong);
            box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.7);
        }
        button.primary {
            flex: 0 0 auto;
            padding: 10px 18px;
            border-radius: 999px;
            border: none;
            background: radial-gradient(circle at top left, var(--accent-strong), #0ea5e9);
            color: #0b1120;
            font-size: 13px;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            cursor: pointer;
            box-shadow: 0 14px 35px rgba(8, 47, 73, 0.8);
            display: inline-flex;
            align-items: center;
            gap: 8px;
            transition: transform 0.12s ease, box-shadow 0.12s ease, filter 0.12s ease;
        }
        button.primary span.dot {
            width: 6px;
            height: 6px;
            border-radius: 999px;
            background: #0b1120;
        }
        button.primary:hover {
            transform: translateY(-1px);
            filter: brightness(1.05);
            box-shadow: 0 20px 45px rgba(8, 47, 73, 0.95);
        }
        button.primary:active {
            transform: translateY(0px) scale(0.99);
            box-shadow: 0 10px 25px rgba(8, 47, 73, 0.8);
        }
        ul.tasks {
            list-style: none;
            display: flex;
            flex-direction: column;
            gap: 10px;
            margin-top: 4px;
        }
        .task-item {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding: 12px 13px;
            cursor: grab;
        }
        .task-item:active {
            cursor: grabbing;
        }
        .task-item.dragging {
            opacity: 0.6;
            cursor: grabbing;
        }
        .task-drag-handle {
            flex-shrink: 0;
            color: var(--muted);
            font-size: 12px;
            padding: 2px 4px;
            user-select: none;
            cursor: grab;
        }
        .task-drag-handle:active {
            cursor: grabbing;
        }
        .task-item .task-main {
            border-radius: 12px;
            border: 1px solid rgba(51, 65, 85, 0.9);
            background: linear-gradient(120deg, rgba(15, 23, 42, 0.96), rgba(15, 23, 42, 0.92));
        }
        .task-main {
            display: flex;
            align-items: center;
            gap: 10px;
            min-width: 0;
            flex: 1;
        }
        .task-indicator {
            width: 16px;
            height: 16px;
            border-radius: 999px;
            border: 2px solid rgba(148, 163, 184, 0.8);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 11px;
        }
        .task-indicator-inner {
            width: 6px;
            height: 6px;
            border-radius: 999px;
            background: var(--accent);
        }
        .task-labels {
            display: flex;
            flex-direction: column;
            gap: 3px;
            min-width: 0;
        }
        .task-name {
            font-size: 13px;
            font-weight: 500;
            white-space: nowrap;
            text-overflow: ellipsis;
            overflow: hidden;
        }
        .task-meta-line {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 11px;
            color: var(--muted);
        }
        .badge {
            padding: 2px 7px;
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 184, 0.8);
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
        }
        .badge-high {
            border-color: rgba(248, 113, 113, 0.85);
            background: radial-gradient(circle at top, rgba(248, 113, 113, 0.2), transparent 65%);
            color: #fecaca;
        }
        .badge-normal {
            border-color: rgba(251, 191, 36, 0.8);
            background: radial-gradient(circle at top, rgba(250, 204, 21, 0.16), transparent 65%);
            color: #fef3c7;
        }
        .status-pill {
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
        }
        .status-pill-open {
            color: var(--muted);
        }
        .status-pill-done {
            color: var(--success);
        }
        .task-actions {
            display: flex;
            align-items: center;
            gap: 8px;
            flex-shrink: 0;
        }
        .chip-link {
            text-decoration: none;
            border-radius: 999px;
            padding: 6px 10px;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.12em;
            border: 1px solid rgba(148, 163, 184, 0.7);
            color: var(--text);
            background: rgba(15, 23, 42, 0.85);
            display: inline-flex;
            align-items: center;
            gap: 6px;
            transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease, transform 0.12s ease;
        }
        .chip-link:hover {
            transform: translateY(-1px);
            border-color: var(--accent-strong);
            color: var(--accent-strong);
        }
        .chip-link-danger {
            border-color: rgba(248, 113, 113, 0.75);
            color: #fecaca;
        }
        .chip-link-danger:hover {
            color: #fecaca;
            border-color: #fb7185;
            background: radial-gradient(circle at top, rgba(239, 68, 68, 0.22), transparent 65%);
        }
        .task-item.high .task-indicator-inner {
            background: var(--danger);
        }
        .task-item.high {
            border-color: rgba(239, 68, 68, 0.85);
            box-shadow: 0 0 20px rgba(248, 113, 113, 0.35);
        }
        .task-item.normal .task-indicator-inner {
            background: var(--warning);
        }
        .task-item.done .task-indicator-inner {
            background: var(--success);
        }
        .task-item.done {
            border-color: rgba(34, 197, 94, 0.75);
            background: linear-gradient(120deg, rgba(5, 46, 22, 0.9), rgba(15, 23, 42, 0.96));
        }
        .task-item.done .task-name {
            text-decoration: line-through;
            color: rgba(148, 163, 184, 0.9);
        }
        .task-item.skipped {
            opacity: 0.7;
            border-style: dashed;
        }
        .task-item.skipped .task-name {
            text-decoration: line-through;
            color: rgba(148, 163, 184, 0.8);
        }
        .panel-secondary {
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
            gap: 0;
        }
        .right-panel-header {
            display: flex;
            justify-content: flex-end;
            padding: 4px 8px 0;
            margin-bottom: 4px;
        }
        .widget-customize-btn {
            background: none;
            border: 1px solid var(--border);
            border-radius: 8px;
            color: var(--muted);
            font-size: 14px;
            padding: 4px 8px;
            cursor: pointer;
        }
        .widget-customize-btn:hover {
            color: var(--accent-strong);
            border-color: var(--accent-strong);
        }
        .widget-block { margin-top: 16px; }
        .widget-block:first-child { margin-top: 0; }
        .notes-textarea {
            width: 100%;
            margin-top: 8px;
            padding: 10px 12px;
            border-radius: 10px;
            border: 1px solid var(--border);
            background: rgba(15, 23, 42, 0.95);
            color: var(--text);
            font-size: 13px;
            font-family: inherit;
            resize: vertical;
            min-height: 80px;
        }
        .notes-save-btn { margin-top: 8px; }
        .widget-modal-panel { max-width: 380px; }
        .widget-modal-hint { font-size: 12px; color: var(--muted); margin-bottom: 12px; }
        .widget-modal-list { list-style: none; padding: 0; margin: 0; }
        .widget-modal-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 8px 10px;
            margin-bottom: 4px;
            border-radius: 10px;
            border: 1px solid var(--border);
            background: rgba(15, 23, 42, 0.8);
            cursor: grab;
        }
        .widget-modal-item.dragging { opacity: 0.6; }
        .widget-drag-handle { color: var(--muted); font-size: 12px; cursor: grab; user-select: none; }
        .widget-modal-item label { flex: 1; cursor: pointer; font-size: 13px; }
        .right-panel-group {
            display: flex;
            flex-direction: column;
            gap: 0;
            margin-top: 0;
        }
        .daily-score-container {
            border-radius: 14px;
        }
        .monthly-progress-container {
            margin-top: 16px;
        }
        .stat-card {
            padding: 14px 14px 12px;
            border-radius: 14px;
            border: 1px solid rgba(148, 163, 184, 0.4);
            background: radial-gradient(circle at top left, rgba(79, 70, 229, 0.3), rgba(15, 23, 42, 0.98));
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        .stat-label {
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            color: #c7d2fe;
        }
        .stat-value {
            font-size: 26px;
            font-weight: 600;
        }
        .stat-sub {
            font-size: 12px;
            color: var(--muted);
        }
        .legend {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            font-size: 10px;
            color: var(--muted);
        }
        .legend-item {
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }
        .dot {
            width: 7px;
            height: 7px;
            border-radius: 999px;
        }
        .dot-high { background: var(--danger); }
        .dot-normal { background: var(--warning); }
        .dot-done { background: var(--success); }
        .monthly-progress-section {
            padding: 14px 14px 12px;
            border-radius: 14px;
            border: 1px solid rgba(148, 163, 184, 0.4);
            background: radial-gradient(circle at top left, rgba(15, 23, 42, 0.98), rgba(30, 41, 59, 0.6));
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        .streak-row {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 13px;
            color: var(--text);
        }
        .streak-flame { font-size: 1.2em; }
        .streak-flame.streak-glow { filter: drop-shadow(0 0 6px rgba(251, 146, 60, 0.8)); }
        .streak-longest { font-size: 11px; color: var(--muted); }
        .calendar-nav {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-top: 4px;
        }
        .cal-month { font-size: 12px; font-weight: 600; letter-spacing: 0.05em; }
        .cal-arrow {
            color: var(--accent-strong);
            text-decoration: none;
            font-size: 18px;
            padding: 4px 8px;
            border-radius: 8px;
            transition: background 0.15s;
        }
        .cal-arrow:hover { background: rgba(56, 189, 248, 0.2); }
        .cal-current-month {
            padding: 4px 10px;
            border-radius: 999px;
            border: 1px solid rgba(56, 189, 248, 0.5);
            background: rgba(15, 23, 42, 0.9);
            color: var(--accent-strong);
            font-size: 11px;
            text-decoration: none;
            margin-left: 8px;
            transition: background 0.15s, box-shadow 0.15s;
        }
        .cal-current-month:hover {
            background: rgba(56, 189, 248, 0.2);
            box-shadow: 0 0 10px rgba(56, 189, 248, 0.2);
        }
        .cal-grid { display: flex; flex-direction: column; gap: 4px; }
        .cal-row { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; }
        .cal-row.cal-header .cal-cell { font-size: 9px; text-transform: uppercase; letter-spacing: 0.1em; color: var(--muted); text-align: center; }
        .cal-cell { min-width: 0; }
        .cal-day {
            aspect-ratio: 1;
            max-width: 36px;
            min-width: 28px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: transform 0.12s ease, box-shadow 0.12s ease;
            background: rgba(71, 85, 105, 0.9);
            border: 2px solid transparent;
        }
        .cal-day.cal-clickable { text-decoration: none; color: var(--text); }
        .cal-day.cal-clickable:hover { transform: scale(1.1); }
        .cal-filler { background: rgba(51, 65, 85, 0.4); cursor: default; color: var(--muted); }
        .cal-day .day-number { font-size: 11px; font-weight: 600; line-height: 1; }
        .cal-filler .day-number { color: var(--muted); }
        .cal-full { background: var(--success); box-shadow: 0 0 8px rgba(74, 222, 128, 0.5); }
        .cal-full .day-number { color: #020617; }
        .cal-partial { background: conic-gradient(var(--success) calc(var(--pct, 0) * 3.6deg), rgba(51, 65, 85, 0.9) 0); border-color: rgba(74, 222, 128, 0.5); }
        .cal-partial .day-number { color: var(--text); }
        .cal-today { box-shadow: 0 0 0 2px var(--accent-strong); }
        .cal-extra { filter: drop-shadow(0 0 4px rgba(74, 222, 128, 0.7)); }
        .cal-day.cal-clickable { position: relative; }
        .day-tooltip {
            position: absolute;
            bottom: 120%;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(10, 15, 30, 0.95);
            padding: 8px 12px;
            border-radius: 10px;
            font-size: 12px;
            opacity: 0;
            pointer-events: none;
            transition: opacity 0.15s ease;
            white-space: nowrap;
            z-index: 100;
            border: 1px solid rgba(148, 163, 184, 0.35);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
            max-width: min(240px, calc(100vw - 2rem));
        }
        .panel-secondary .cal-grid { overflow: visible; }
        .panel-secondary { overflow: visible; }
        .cal-day.cal-clickable:hover .day-tooltip { opacity: 1; }
        .day-tooltip strong { display: block; margin-bottom: 4px; font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--accent-strong); }
        .day-tooltip .tooltip-line { margin: 2px 0; }
        .power-list-cta-text { font-size: 12px; color: var(--muted); margin-bottom: 10px; }
        .power-list-cta { display: inline-block; margin-top: 4px; }
        .power-list-items { list-style: none; padding: 0; margin: 0; }
        .power-list-row { display: flex; align-items: center; gap: 10px; padding: 8px 10px; margin-bottom: 6px; border-radius: 10px; border: 1px solid rgba(148, 163, 184, 0.25); background: rgba(15, 23, 42, 0.6); transition: border-color 0.15s, background 0.15s; }
        .power-list-row.power-list-done { border-color: rgba(74, 222, 128, 0.4); background: rgba(34, 197, 94, 0.12); }
        .power-list-check { width: 22px; height: 22px; border-radius: 50%; border: 2px solid rgba(148, 163, 184, 0.6); background: transparent; cursor: pointer; flex-shrink: 0; display: flex; align-items: center; justify-content: center; color: #020617; font-size: 12px; }
        .power-list-row.power-list-done .power-list-check { border-color: var(--success); background: var(--success); }
        .power-list-text { flex: 1; font-size: 12px; }
        .power-list-badge { font-size: 10px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }
        .power-list-result { margin-top: 10px; font-weight: 600; font-size: 14px; text-align: center; padding: 6px; border-radius: 8px; }
        .power-list-result.power-list-win { color: var(--success); background: rgba(74, 222, 128, 0.15); }
        .power-list-result.power-list-loss { color: #f87171; background: rgba(248, 113, 113, 0.15); }
        .power-list-habit-btn { background: none; border: none; color: var(--muted); font-size: 10px; text-transform: uppercase; letter-spacing: 0.08em; cursor: pointer; padding: 2px 6px; }
        .power-list-habit-btn:hover { color: var(--accent-strong); }
        .footer {
            padding: 10px 24px 16px;
            border-top: 1px solid rgba(30, 41, 59, 0.95);
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 11px;
            color: var(--muted);
        }
        .footer span.accent {
            color: var(--accent-strong);
        }
        .task-menu-trigger {
            width: 28px;
            height: 28px;
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 184, 0.5);
            background: rgba(15, 23, 42, 0.9);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            color: var(--muted);
            transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease, transform 0.1s ease;
            padding: 0;
        }
        .task-menu-trigger:hover {
            border-color: var(--accent-strong);
            color: var(--accent-strong);
            background: rgba(15, 23, 42, 0.95);
            transform: translateY(-1px);
        }
        .task-menu-trigger span {
            font-size: 16px;
            line-height: 0;
        }
        .task-menu {
            position: absolute;
            right: 0;
            top: 32px;
            min-width: 220px;
            padding: 10px 10px 8px;
            border-radius: 14px;
            background: radial-gradient(circle at top left, rgba(15, 23, 42, 0.98), rgba(15, 23, 42, 0.96));
            border: 1px solid rgba(148, 163, 184, 0.55);
            box-shadow: 0 18px 45px rgba(15, 23, 42, 0.96);
            z-index: 10;
            display: none;
        }
        .task-menu.open {
            display: block;
        }
        .task-menu-section {
            padding: 6px 4px;
        }
        .task-menu-section + .task-menu-section {
            border-top: 1px solid rgba(30, 41, 59, 0.9);
            margin-top: 4px;
        }
        .task-menu-label {
            font-size: 10px;
            letter-spacing: 0.16em;
            text-transform: uppercase;
            color: var(--muted);
            margin-bottom: 6px;
        }
        .task-menu-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            margin-bottom: 4px;
        }
        .task-menu-row:last-child {
            margin-bottom: 0;
        }
        .pill-button {
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 184, 0.7);
            background: rgba(15, 23, 42, 0.9);
            padding: 5px 10px;
            font-size: 11px;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            color: var(--text);
            cursor: pointer;
        }
        .pill-button.active {
            border-color: var(--accent-strong);
            color: var(--accent-strong);
        }
        .pill-button-danger {
            border-color: rgba(248, 113, 113, 0.85);
            color: #fecaca;
        }
        .task-menu select,
        .task-menu input[type="number"] {
            width: 100%;
            padding: 5px 8px;
            border-radius: 999px;
            border: 1px solid var(--border);
            background: rgba(15, 23, 42, 0.9);
            color: var(--text);
            font-size: 11px;
            outline: none;
        }
        .dow-list {
            display: flex;
            flex-wrap: wrap;
            gap: 4px;
            margin-top: 4px;
        }
        .dow-chip {
            font-size: 10px;
            padding: 3px 6px;
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 184, 0.7);
            cursor: pointer;
        }
        .dow-chip input {
            display: none;
        }
        .dow-chip.active {
            border-color: var(--accent-strong);
            color: var(--accent-strong);
            background: rgba(15, 23, 42, 0.9);
        }
        .goal-period-options {
            display: flex;
            flex-wrap: wrap;
            gap: 8px 12px;
            margin-top: 4px;
        }
        .goal-period-option {
            font-size: 12px;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }
        .goal-period-option input { accent-color: var(--accent-strong); }
        .dow-circle-list {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 8px;
        }
        .dow-circle {
            width: 36px;
            height: 36px;
            border-radius: 50%;
            border: 2px solid rgba(148, 163, 184, 0.6);
            background: rgba(15, 23, 42, 0.9);
            color: var(--muted);
            font-size: 10px;
            font-weight: 600;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            transition: border-color 0.15s, background 0.15s, color 0.15s;
        }
        .dow-circle input { display: none; }
        .dow-circle.active {
            border-color: var(--accent-strong);
            background: rgba(56, 189, 248, 0.2);
            color: var(--accent-strong);
        }
        .dow-circle:hover { border-color: var(--accent-strong); }
        .progress-row {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-top: 6px;
        }
        .progress-bar {
            position: relative;
            flex: 1;
            height: 6px;
            border-radius: 999px;
            background: rgba(15, 23, 42, 0.95);
            overflow: hidden;
            border: 1px solid rgba(30, 64, 175, 0.8);
        }
        .progress-fill {
            position: absolute;
            top: 0;
            left: 0;
            bottom: 0;
            border-radius: inherit;
            background: linear-gradient(90deg, #22d3ee, #38bdf8, #4ade80);
        }
        .progress-label {
            font-size: 10px;
            color: var(--muted);
            min-width: 70px;
            text-align: right;
        }
        .inc-button, .dec-button {
            border-radius: 999px;
            border: 1px solid rgba(56, 189, 248, 0.8);
            background: radial-gradient(circle at top left, rgba(15, 23, 42, 0.96), rgba(15, 23, 42, 0.98));
            color: var(--accent-strong);
            padding: 4px 9px;
            font-size: 11px;
            cursor: pointer;
        }
        .inc-button:active, .dec-button:active {
            transform: translateY(1px);
        }
        .add-circle-in-panel {
            width: 40px;
            height: 40px;
            border-radius: 999px;
            border: 1px solid rgba(56, 189, 248, 0.6);
            background: radial-gradient(circle at top left, rgba(15, 23, 42, 0.98), rgba(15, 23, 42, 0.96));
            color: #e0f2fe;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 22px;
            cursor: pointer;
            box-shadow: 0 0 12px rgba(56, 189, 248, 0.25);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        .add-circle-in-panel:hover {
            transform: scale(1.05);
            box-shadow: 0 0 18px rgba(56, 189, 248, 0.35);
        }
        .add-circle-in-panel:active {
            transform: scale(0.98);
        }
        .modal-backdrop {
            position: fixed;
            inset: 0;
            background: rgba(15, 23, 42, 0.85);
            display: none;
            align-items: center;
            justify-content: center;
            z-index: 40;
        }
        .modal-backdrop.open {
            display: flex;
        }
        .modal-panel {
            width: 100%;
            max-width: 520px;
            border-radius: 24px;
            border: 1px solid rgba(148, 163, 184, 0.5);
            background: radial-gradient(circle at top left, rgba(15, 23, 42, 0.99), rgba(15, 23, 42, 0.97));
            box-shadow: 0 28px 80px rgba(15, 23, 42, 1);
            padding: 20px 20px 18px;
        }
        .modal-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 12px;
        }
        .modal-title {
            font-size: 14px;
            letter-spacing: 0.18em;
            text-transform: uppercase;
            color: var(--muted);
        }
        .modal-close {
            background: transparent;
            border: none;
            color: var(--muted);
            cursor: pointer;
            font-size: 18px;
        }
        .modal-grid {
            display: grid;
            grid-template-columns: 1.4fr 1.4fr;
            gap: 10px 16px;
        }
        .modal-grid-full {
            grid-column: 1 / -1;
        }
        .field-label-sm {
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            color: var(--muted);
            margin-bottom: 4px;
        }
        .input-pill, .select-pill {
            width: 100%;
            padding: 8px 10px;
            border-radius: 999px;
            border: 1px solid var(--border);
            background: rgba(15, 23, 42, 0.98);
            color: var(--text);
            font-size: 12px;
            outline: none;
        }
        .emoji-suggestions {
            display: flex;
            flex-wrap: wrap;
            gap: 4px;
            margin-top: 4px;
        }
        .emoji-chip {
            cursor: pointer;
            padding: 3px 6px;
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 184, 0.6);
            font-size: 14px;
            background: rgba(15, 23, 42, 0.9);
        }
        .modal-footer {
            margin-top: 14px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 11px;
            color: var(--muted);
        }
        .modal-footer .actions {
            display: flex;
            gap: 8px;
        }
        .app-layout {
            display: flex;
            min-height: 100vh;
            width: 100%;
            max-width: 1200px;
            margin: 0 auto;
        }
        .left-nav {
            width: 160px;
            flex-shrink: 0;
            padding: 24px 12px;
            border-right: 1px solid rgba(148, 163, 184, 0.25);
            background: radial-gradient(circle at top left, rgba(15, 23, 42, 0.95), rgba(15, 23, 42, 0.85));
        }
        .nav-item {
            display: block;
            padding: 10px 12px;
            margin-bottom: 4px;
            border-radius: 12px;
            color: var(--muted);
            text-decoration: none;
            font-size: 12px;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            transition: color 0.15s ease, background 0.15s ease;
        }
        .nav-item:hover {
            color: var(--accent-strong);
            background: rgba(34, 211, 238, 0.1);
        }
        .nav-item.active {
            color: var(--accent-strong);
            background: rgba(34, 211, 238, 0.15);
        }
        .main-content {
            flex: 1;
            padding: 32px 16px;
            display: flex;
            align-items: flex-start;
            justify-content: center;
        }
    </style>
</head>
<body>
<div class="app-layout">
    <nav class="left-nav">
        <a href="{{ url_for('home') }}" class="nav-item {{ 'active' if request.endpoint == 'home' else '' }}">Dashboard</a>
        <a href="{{ url_for('power_list_progress') }}" class="nav-item {{ 'active' if request.endpoint == 'power_list_progress' else '' }}">Power List Progress</a>
        <a href="{{ url_for('progress_view') }}" class="nav-item {{ 'active' if request.endpoint == 'progress_view' else '' }}">Progress</a>
    </nav>
    <main class="main-content">
<div class="frame">
    <div class="frame-header">
        <div class="frame-header-left">
            <div class="app-logo">
                <img src="{{ url_for('static', filename='apex-logo.png') }}" alt="Apex One logo">
            </div>
            <div class="app-title">
                <div class="app-title-main">Apex One</div>
                <div class="app-title-sub">Execution OS · Daily Systems Console</div>
            </div>
        </div>
        <div style="display:flex; align-items:center; gap:10px;">
            <a href="{{ url_for('power_list_setup') }}" class="pill-power-list" title="Power List">♠ Power List</a>
            <div class="badge-score">
                <span class="badge-score-label">Score</span>
                <span class="badge-score-value">{{ score }}</span>
            </div>
        </div>
    </div>
    <div class="frame-body">
        <div class="panel">
            <div class="panel-inner">
                <div class="queue-header">
                    <div class="queue-left">
                        <span class="pill pill-title">Habits and Commitments</span>
                        <span class="pill pill-date">{{ header_date_formatted }}</span>
                    </div>
                    <div class="queue-right">
                        <span class="pill pill-counter">{{ total_active }} active</span>
                        <button type="button" class="pill-btn add-btn" onclick="openCreateModal()" title="Add habit">+</button>
                    </div>
                </div>
                {% for section in groups %}
                <div style="margin-top:10px;">
                    <div style="display:flex; align-items:center; gap:8px; margin-bottom:6px;">
                        {% if section.group.icon %}
                            <div style="font-size:14px;">{{ section.group.icon }}</div>
                        {% endif %}
                        <div style="font-size:11px; letter-spacing:0.16em; text-transform:uppercase; color:var(--muted);">
                            {{ section.group.name }}
                        </div>
                    </div>
                    <ul class="tasks task-list-sortable" data-group-id="{{ section.group.id }}">
                    {% for task in section.tasks %}
                    <li class="task-item {{ 'done' if task.completed else task.impact }} {% if task.skipped_today %}skipped{% endif %}" data-task-id="{{ task.id }}" draggable="true">
                        <span class="task-drag-handle" title="Drag to reorder">⋮⋮</span>
                        <div class="task-main">
                            <div class="task-indicator">
                                <div class="task-indicator-inner"></div>
                            </div>
                            <div class="task-labels">
                                <div class="task-name">
                                    {% if task.icon %}<span style="margin-right:4px;">{{ task.icon }}</span>{% endif %}
                                    {{ task.name }}
                                </div>
                                <div class="task-meta-line">
                                    <span class="badge {% if task.impact == 'high' %}badge-high{% else %}badge-normal{% endif %}">
                                        {{ task.impact }} priority
                                    </span>
                                    <span class="status-pill {% if task.skipped_today %}status-pill-open{% elif task.completed %}status-pill-done{% else %}status-pill-open{% endif %}">
                                        {% if task.skipped_today %}Skipped{% elif task.completed %}Completed{% else %}Pending{% endif %}
                                    </span>
                                </div>
                                <div class="progress-row">
                                    <div class="progress-bar">
                                        {% set pct = (task.progress / task.goal * 100) if task.goal else 0 %}
                                        <div class="progress-fill" style="width: {{ pct if pct <= 100 else 100 }}%;"></div>
                                    </div>
                                    <div class="progress-label">
                                        {{ task.progress | round(0) }} / {{ task.goal | round(0) }}
                                    </div>
                                </div>
                            </div>
                        </div>
                        <div class="task-actions">
                            {% if (task.progress or 0) > 0 or task.completed %}
                            <form method="POST" action="{{ url_for('task_decrement', task_id=task.id) }}">
                                <button type="submit" class="dec-button">−{{ task.step_size | default(1) | round(0) }}</button>
                            </form>
                            {% endif %}
                            <form method="POST" action="{{ url_for('task_complete', task_id=task.id) }}">
                                {% if not task.completed and not task.skipped_today %}
                                <button type="submit" class="chip-link">
                                    <span>Complete</span>
                                </button>
                                {% endif %}
                            </form>
                            <form method="POST" action="{{ url_for('task_increment', task_id=task.id) }}">
                                <button type="submit" class="inc-button">+{{ task.step_size | default(1) | round(0) }}</button>
                            </form>
                            <div style="position: relative;">
                                <button type="button" class="task-menu-trigger" data-task-menu="{{ task.id }}">
                                    <span>⋯</span>
                                </button>
                                <div class="task-menu" id="menu-{{ task.id }}">
                                    <div class="task-menu-section">
                                        <div class="task-menu-label">Priority</div>
                                        <div class="task-menu-row">
                                            <form method="POST" action="{{ url_for('task_set_impact', task_id=task.id) }}">
                                                <input type="hidden" name="impact" value="normal">
                                                <button type="submit" class="pill-button {% if task.impact == 'normal' %}active{% endif %}">Normal</button>
                                            </form>
                                            <form method="POST" action="{{ url_for('task_set_impact', task_id=task.id) }}">
                                                <input type="hidden" name="impact" value="high">
                                                <button type="submit" class="pill-button {% if task.impact == 'high' %}active{% endif %}">High</button>
                                            </form>
                                        </div>
                                    </div>
                                    <div class="task-menu-section">
                                        <div class="task-menu-label">Progress</div>
                                        <form method="POST" action="{{ url_for('task_set_metrics', task_id=task.id) }}">
                                            <div class="task-menu-row">
                                                <input type="number" name="goal" min="1" step="1" placeholder="Goal"
                                                       value="{{ task.goal | round(0) }}">
                                            </div>
                                            <div class="task-menu-row">
                                                <input type="number" name="step_size" min="1" step="1" placeholder="Step size"
                                                       value="{{ task.step_size | default(1) | round(0) }}">
                                            </div>
                                            <div style="margin-top:6px; text-align:right;">
                                                <button type="submit" class="pill-button">Save</button>
                                            </div>
                                        </form>
                                    </div>
                                    <div class="task-menu-section">
                                        <div class="task-menu-label">Group</div>
                                        <form method="POST" action="{{ url_for('task_set_group_route', task_id=task.id) }}">
                                            <select name="group_id">
                                                <option value="{{ default_unassigned_id }}" {% if (task.group_id or default_unassigned_id) == default_unassigned_id %}selected{% endif %}>Unassigned</option>
                                                {% for g in all_groups %}
                                                    {% if g.id != default_unassigned_id %}
                                                <option value="{{ g.id }}" {% if task.group_id == g.id %}selected{% endif %}>{{ g.name }}</option>
                                                    {% endif %}
                                                {% endfor %}
                                            </select>
                                            <div style="margin-top:8px; text-align:right;">
                                                <button type="submit" class="pill-button">Save</button>
                                            </div>
                                        </form>
                                    </div>
                                    <div class="task-menu-section">
                                        <div class="task-menu-label">Lifecycle</div>
                                        <form method="POST" action="{{ url_for('task_set_lifecycle_route', task_id=task.id) }}">
                                            <div class="task-menu-row">
                                                <label class="task-menu-label-inline">Start</label>
                                                <input type="date" name="start_date" value="{{ task.start_date or today_iso }}" style="width:100%; font-size:11px; padding:4px 8px; border-radius:8px; border:1px solid var(--border); background:var(--bg-elevated); color:var(--text);" />
                                            </div>
                                            <label class="task-menu-row" style="display:flex; align-items:center; gap:6px; font-size:11px;">
                                                <input type="checkbox" name="set_end_date" {% if task.end_date %}checked{% endif %} onchange="toggleEndDateMenu(this, '{{ task.id }}')" />
                                                Set end date
                                            </label>
                                            <div id="lifecycle-end-{{ task.id }}" class="task-menu-row" style="{% if not task.end_date %}display:none;{% endif %}">
                                                <input type="date" name="end_date" value="{{ task.end_date or '' }}" min="{{ task.start_date or today_iso }}" style="width:100%; font-size:11px; padding:4px 8px; border-radius:8px; border:1px solid var(--border); background:var(--bg-elevated); color:var(--text);" />
                                            </div>
                                            <div style="margin-top:8px; text-align:right;">
                                                <button type="submit" class="pill-button">Save</button>
                                            </div>
                                        </form>
                                    </div>
                                    <div class="task-menu-section">
                                        <div class="task-menu-label">Goal Period</div>
                                        <form method="POST" action="{{ url_for('task_set_frequency', task_id=task.id) }}">
                                            <div class="goal-period-options">
                                                {% set gp = task.get('goal_period') or 'daily' %}
                                                <label class="goal-period-option"><input type="radio" name="goal_period" value="daily" {% if gp == 'daily' %}checked{% endif %}> Daily</label>
                                                <label class="goal-period-option"><input type="radio" name="goal_period" value="weekly" {% if gp == 'weekly' %}checked{% endif %}> Weekly</label>
                                                <label class="goal-period-option"><input type="radio" name="goal_period" value="monthly" {% if gp == 'monthly' %}checked{% endif %}> Monthly</label>
                                                <label class="goal-period-option"><input type="radio" name="goal_period" value="quarterly" {% if gp == 'quarterly' %}checked{% endif %}> Quarterly</label>
                                                <label class="goal-period-option"><input type="radio" name="goal_period" value="yearly" {% if gp == 'yearly' %}checked{% endif %}> Yearly</label>
                                            </div>
                                            <div class="task-menu-label" style="margin-top:8px;">Frequency</div>
                                            <div class="field-label-sm" style="font-weight:normal; color:var(--muted); font-size:10px;">Specific days of the week</div>
                                            <div class="dow-circle-list">
                                                {% set dow_labels = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'] %}
                                                {% set task_dow = task.get('days_of_week') or [0,1,2,3,4,5,6] %}
                                                {% for idx in range(7) %}
                                                <label class="dow-circle {% if idx in task_dow %}active{% endif %}">
                                                    <input type="checkbox" name="days_of_week" value="{{ idx }}" {% if idx in task_dow %}checked{% endif %}>
                                                    <span>{{ dow_labels[idx] }}</span>
                                                </label>
                                                {% endfor %}
                                            </div>
                                            <div style="margin-top:8px; text-align:right;">
                                                <button type="submit" class="pill-button">Save</button>
                                            </div>
                                        </form>
                                    </div>
                                    <div class="task-menu-section">
                                        <div class="task-menu-label">Today</div>
                                        <div class="task-menu-row">
                                            <form method="POST" action="{{ url_for('task_skip_toggle', task_id=task.id) }}">
                                                <button type="submit" class="pill-button {% if task.skipped_today %}active{% endif %}">
                                                    {% if task.skipped_today %}Unskip today{% else %}Skip for today{% endif %}
                                                </button>
                                            </form>
                                        </div>
                                        <div class="task-menu-row">
                                            <form method="POST" action="{{ url_for('task_delete', task_id=task.id) }}" onsubmit="return confirm('This is permanent. Delete task?');">
                                                <button type="submit" class="pill-button pill-button-danger">
                                                    Delete task
                                                </button>
                                            </form>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </li>
                    {% endfor %}
                    </ul>
                </div>
                {% endfor %}
            </div>
        </div>
        <div class="panel panel-secondary">
            <div class="right-panel-header">
                <button type="button" class="widget-customize-btn" onclick="openWidgetModal()" title="Customize widgets">⚙</button>
            </div>
            <div class="right-panel-group">
                {% for widget_id in right_panel_widgets %}
                {% if widget_id not in hidden_widgets %}
                {% if widget_id == 'daily_score' %}
                <div class="stat-card daily-score-container widget-block">
                    <div class="stat-label">Daily Execution Score</div>
                    <div class="stat-value">{{ score }}</div>
                    <div class="stat-sub">
                        This number combines completed tasks, missed high‑impact items, and habits to give you a single signal for how hard you shipped today.
                    </div>
                </div>
                {% elif widget_id == 'monthly_progress' %}
                <div class="monthly-progress-section monthly-progress-container widget-block">
                    <div class="stat-label">Monthly Habit Progress</div>
                    <div class="streak-row">
                        <span class="streak-flame {% if current_streak > 10 %}streak-glow{% endif %}">🔥</span>
                        <span class="streak-text">Current Streak: <strong>{{ current_streak }}</strong> days</span>
                    </div>
                    {% if longest_streak %}
                    <div class="streak-longest">Longest: {{ longest_streak }} days</div>
                    {% endif %}
                    <div class="calendar-nav">
                        <a href="{{ url_for('month_view', year=prev_year, month=prev_month) }}" class="cal-arrow" aria-label="Previous month">‹</a>
                        <span class="cal-month">{{ month_name }}</span>
                        <a href="{{ url_for('month_view', year=next_year, month=next_month) }}" class="cal-arrow" aria-label="Next month">›</a>
                        {% if display_year != today_year or display_month != today_month %}
                        <a href="{{ url_for('month_view', year=today_year, month=today_month) }}" class="cal-current-month">Current Month</a>
                        {% endif %}
                    </div>
                    <div class="cal-grid" role="grid">
                        <div class="cal-row cal-header">
                            <span class="cal-cell">Mon</span><span class="cal-cell">Tue</span><span class="cal-cell">Wed</span><span class="cal-cell">Thu</span><span class="cal-cell">Fri</span><span class="cal-cell">Sat</span><span class="cal-cell">Sun</span>
                        </div>
                        {% for row in calendar_rows %}
                        <div class="cal-row">
                            {% for cell in row %}
                            {% if cell.is_filler %}
                            <div class="cal-cell cal-day cal-filler" title="Other month"><span class="day-number">—</span></div>
                            {% else %}
                            <a href="{{ url_for('day_view', date_str=cell.date_str) }}" class="cal-cell cal-day cal-clickable day-node {% if cell.is_today %}cal-today{% endif %} {% if cell.is_full %}cal-full{% endif %} {% if cell.base > 0 and cell.base < 100 %}cal-partial{% endif %} {% if cell.has_extra %}cal-extra{% endif %}" style="--pct: {{ cell.base }};">
                                <span class="day-number">{{ cell.day_num }}</span>
                                <div class="day-tooltip">
                                    <strong>{{ cell.date_formatted }}</strong>
                                    <div class="tooltip-line">Score: {{ cell.base }}{% if cell.has_extra %} ({{ cell.total }} total){% else %} / 100{% endif %}</div>
                                    <div class="tooltip-line">Completed: {{ cell.completed_count }} / {{ cell.active_count }}</div>
                                    <div class="tooltip-line">High Impact: {{ cell.high_completed_count }}</div>
                                </div>
                            </a>
                            {% endif %}
                            {% endfor %}
                        </div>
                        {% endfor %}
                    </div>
                </div>
                {% elif widget_id == 'power_list' %}
                <div class="power-list-module stat-card widget-block" style="margin-top: 16px; border-radius: 14px;">
                    <div class="stat-label">Power List</div>
                    {% if not power_list_today %}
                    <p class="power-list-cta-text">Exactly 5 tasks. 5/5 = WIN. Anything less = LOSS.</p>
                    <a href="{{ url_for('power_list_setup') }}" class="pill-button power-list-cta">Set today's Power List</a>
                    {% else %}
                    <ul class="power-list-items">
                        {% for item in power_list_today.get('items', []) %}
                        <li class="power-list-row {% if item.completed %}power-list-done{% endif %}">
                            <button type="button" class="power-list-check" data-item-id="{{ item.id }}" data-completed="{{ '1' if item.completed else '0' }}" onclick="powerListToggle('{{ item.id }}', {{ 'true' if item.completed else 'false' }})" aria-label="Toggle complete">
                                {% if item.completed %}<span class="power-list-check-fill">✓</span>{% endif %}
                            </button>
                            <span class="power-list-text">{{ item.text }}</span>
                            {% if item.habit_formed %}<span class="power-list-badge">Habit Formed</span>{% else %}
                            <form method="POST" action="{{ url_for('power_list_habit_formed') }}" style="display:inline;">
                                <input type="hidden" name="date_str" value="{{ today_iso }}">
                                <input type="hidden" name="item_id" value="{{ item.id }}">
                                <button type="submit" class="power-list-habit-btn">Habit formed</button>
                            </form>
                            {% endif %}
                        </li>
                        {% endfor %}
                    </ul>
                    {% if power_list_result %}<div class="power-list-result power-list-{{ power_list_result|lower }}">{{ power_list_result }}</div>{% endif %}
                    {% if power_list_has_habit %}
                    <p class="power-list-cta-text" style="margin-top:8px;">Replace it tomorrow with the next growth lever.</p>
                    {% endif %}
                    {% endif %}
                </div>
                {% elif widget_id == 'notes' %}
                <div class="stat-card notes-widget widget-block" style="margin-top: 16px; border-radius: 14px;">
                    <div class="stat-label">Notes</div>
                    <textarea id="notes-textarea" class="notes-textarea" rows="4" placeholder="Quick notes…">{{ notes_content }}</textarea>
                    <button type="button" class="pill-button notes-save-btn" onclick="saveNotes()">Save</button>
                </div>
                {% elif widget_id == 'legend' %}
                <div class="stat-card widget-block legend-widget" style="background: radial-gradient(circle at top right, rgba(34, 211, 238, 0.35), rgba(15, 23, 42, 0.98)); border-radius: 14px; margin-top: 16px;">
                    <div class="stat-label">Legend</div>
                    <div class="legend">
                        <div class="legend-item">
                            <span class="dot dot-high"></span>
                            <span>High‑impact task</span>
                        </div>
                        <div class="legend-item">
                            <span class="dot dot-normal"></span>
                            <span>Normal task</span>
                        </div>
                        <div class="legend-item">
                            <span class="dot dot-done"></span>
                            <span>Completed</span>
                        </div>
                    </div>
                </div>
                {% endif %}
                {% endif %}
                {% endfor %}
            </div>
        </div>

<div class="modal-backdrop" id="widget-modal">
    <div class="modal-panel widget-modal-panel">
        <div class="modal-header">
            <div class="modal-title">Customize right panel</div>
            <button type="button" class="modal-close" onclick="closeWidgetModal()">×</button>
        </div>
        <p class="widget-modal-hint">Toggle visibility and drag to reorder.</p>
        <ul id="widget-modal-list" class="widget-modal-list">
            {% set widget_labels = {'daily_score': 'Daily Score', 'monthly_progress': 'Monthly Habit Progress', 'power_list': 'Power List', 'notes': 'Notes', 'legend': 'Legend'} %}
            {% for w in right_panel_widgets %}
            <li class="widget-modal-item" data-widget-id="{{ w }}"><span class="widget-drag-handle">⋮⋮</span><label><input type="checkbox" class="widget-visibility" {% if w not in hidden_widgets %}checked{% endif %}> {{ widget_labels.get(w, w) }}</label></li>
            {% endfor %}
        </ul>
        <div class="modal-footer" style="margin-top:12px;">
            <button type="button" class="pill-button" onclick="closeWidgetModal()">Cancel</button>
            <button type="button" class="primary" onclick="saveWidgetOrder()">Save</button>
        </div>
    </div>
</div>
    </div>
    <div class="footer">
        <span>Execution OS · v0.1</span>
        <span>Designed for <span class="accent">daily momentum</span></span>
    </div>
</div>
    </main>
</div>

<div class="modal-backdrop" id="create-modal">
    <div class="modal-panel">
        <div class="modal-header">
            <div class="modal-title">New Item</div>
            <button type="button" class="modal-close" onclick="closeCreateModal()">×</button>
        </div>
        <form method="POST" action="{{ url_for('task_create') }}">
            <div class="modal-grid">
                <div>
                    <div class="field-label-sm">Icon</div>
                    <input class="input-pill" name="icon" id="icon-input" maxlength="3" placeholder="💪" />
                    <div class="emoji-suggestions">
                        {% for e in ['💪','💧','📚','🧠','🙏','🧘','🏃','🍽️','💼'] %}
                            <span class="emoji-chip" onclick="setIcon('{{ e }}')">{{ e }}</span>
                        {% endfor %}
                    </div>
                </div>
                <div>
                    <div class="field-label-sm">Name</div>
                    <input class="input-pill" name="name" placeholder="What are you executing?" required />
                </div>
                <div>
                    <div class="field-label-sm">Start date</div>
                    <input class="input-pill" type="date" name="start_date" id="new-item-start-date" value="{{ today_iso }}" required />
                </div>
                <div class="modal-grid-full">
                    <label class="field-label-sm" style="display:flex; align-items:center; gap:8px;">
                        <input type="checkbox" name="set_end_date" id="new-item-set-end" onchange="toggleEndDateNew(this)">
                        Set end date
                    </label>
                    <div id="new-item-end-date-wrap" style="margin-top:6px; display:none;">
                        <input class="input-pill" type="date" name="end_date" id="new-item-end-date" min="" />
                    </div>
                </div>
                <div>
                    <div class="field-label-sm">Priority</div>
                    <select class="select-pill" name="impact">
                        <option value="normal">Normal</option>
                        <option value="high">High impact</option>
                    </select>
                </div>
                <div>
                    <div class="field-label-sm">Group</div>
                    <select class="select-pill" name="group_id" id="new-item-group-id" onchange="onNewItemGroupChange(this)">
                        <option value="{{ default_unassigned_id }}" selected>Unassigned</option>
                        {% for g in all_groups %}
                            {% if g.id != default_unassigned_id %}
                        <option value="{{ g.id }}">{{ g.name }}</option>
                            {% endif %}
                        {% endfor %}
                        <option value="**create**">+ Create new group…</option>
                    </select>
                    <div id="inline-create-group" style="margin-top:8px; display:none;">
                        <input class="input-pill" type="text" id="inline-group-name" placeholder="Group name (required)" style="margin-bottom:6px; width:100%;" />
                        <input class="input-pill" type="text" id="inline-group-icon" placeholder="Icon (optional)" style="margin-bottom:6px; max-width:120px;" />
                        <button type="button" class="pill-button" onclick="createGroupInline()">Create Group</button>
                    </div>
                </div>
                <div class="modal-grid-full">
                    <div class="field-label-sm">Goal Period</div>
                    <div class="goal-period-options">
                        <label class="goal-period-option"><input type="radio" name="goal_period" value="daily" checked> Daily</label>
                        <label class="goal-period-option"><input type="radio" name="goal_period" value="weekly"> Weekly</label>
                        <label class="goal-period-option"><input type="radio" name="goal_period" value="monthly"> Monthly</label>
                        <label class="goal-period-option"><input type="radio" name="goal_period" value="quarterly"> Quarterly</label>
                        <label class="goal-period-option"><input type="radio" name="goal_period" value="yearly"> Yearly</label>
                    </div>
                </div>
                <div class="modal-grid-full">
                    <div class="field-label-sm">Frequency</div>
                    <div class="field-label-sm" style="font-weight:normal; color:var(--muted); font-size:11px;">Specific days of the week</div>
                    <div class="dow-circle-list">
                        {% set dow_labels = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'] %}
                        {% for idx in range(7) %}
                        <label class="dow-circle active">
                            <input type="checkbox" name="days_of_week" value="{{ idx }}" checked>
                            <span>{{ dow_labels[idx] }}</span>
                        </label>
                        {% endfor %}
                    </div>
                </div>
                <input type="hidden" name="repeat_type" value="daily">
                <div>
                    <div class="field-label-sm">Goal</div>
                    <input class="input-pill" type="number" name="goal" min="1" step="1" placeholder="e.g. 100" />
                </div>
                <div>
                    <div class="field-label-sm">Increment</div>
                    <input class="input-pill" type="number" name="step_size" min="1" step="1" placeholder="e.g. 10" />
                </div>
            </div>
            <div class="modal-footer">
                <span>Need more control? Manage groups on the <a href="{{ url_for('groups_view') }}" style="color:var(--accent-strong); text-decoration:none;">Groups page</a>.</span>
                <div class="actions">
                    <button type="button" class="pill-button" onclick="closeCreateModal()">Cancel</button>
                    <button type="submit" class="primary">
                        <span class="dot"></span>
                        <span>Create</span>
                    </button>
                </div>
            </div>
        </form>
    </div>
</div>

<script>
    function closeAllMenus() {
        document.querySelectorAll(".task-menu").forEach(function (menu) {
            menu.classList.remove("open");
        });
    }

    document.addEventListener("click", function (event) {
        const trigger = event.target.closest(".task-menu-trigger");
        if (trigger) {
            const id = trigger.getAttribute("data-task-menu");
            const menu = document.getElementById("menu-" + id);
            if (menu) {
                const isOpen = menu.classList.contains("open");
                closeAllMenus();
                if (!isOpen) {
                    menu.classList.add("open");
                }
            }
            event.stopPropagation();
            return;
        }
        if (!event.target.closest(".task-menu")) {
            closeAllMenus();
        }
    });

    (function initTaskReorder() {
        var lists = document.querySelectorAll(".task-list-sortable");
        lists.forEach(function (ul) {
            var groupId = ul.getAttribute("data-group-id");
            if (!groupId) return;
            var items = ul.querySelectorAll("li[data-task-id]");
            items.forEach(function (li) {
                li.addEventListener("dragstart", function (e) {
                    e.dataTransfer.setData("text/plain", li.getAttribute("data-task-id"));
                    e.dataTransfer.effectAllowed = "move";
                    li.classList.add("dragging");
                });
                li.addEventListener("dragend", function () {
                    li.classList.remove("dragging");
                });
            });
            ul.addEventListener("dragover", function (e) {
                e.preventDefault();
                e.dataTransfer.dropEffect = "move";
                var dragging = ul.querySelector("li.dragging");
                var after = Array.from(ul.querySelectorAll("li[data-task-id]")).find(function (node) {
                    var rect = node.getBoundingClientRect();
                    return node !== dragging && e.clientY < rect.top + rect.height / 2;
                });
                if (dragging && after && dragging !== after) {
                    ul.insertBefore(dragging, after);
                } else if (dragging && !after) {
                    ul.appendChild(dragging);
                }
            });
            ul.addEventListener("drop", function (e) {
                e.preventDefault();
                var orderedIds = Array.from(ul.querySelectorAll("li[data-task-id]")).map(function (node) {
                    return node.getAttribute("data-task-id");
                });
                fetch("{{ url_for('reorder') }}", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ group_id: groupId, ordered_ids: orderedIds })
                })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (data && data.ok) location.reload();
                });
            });
        });
    })();

    function onRepeatTypeChange(selectEl, taskId) {
        var type = selectEl.value;
        var monthly = document.getElementById("repeat-monthly-" + taskId);
        var dow = document.getElementById("repeat-dow-" + taskId);
        if (monthly) {
            monthly.style.display = type === "monthly" ? "block" : "none";
        }
        if (dow) {
            dow.style.display = type === "days_of_week" ? "block" : "none";
        }
    }

    function onNewItemGroupChange(selectEl) {
        var block = document.getElementById("inline-create-group");
        if (!block) return;
        block.style.display = selectEl.value === "**create**" ? "block" : "none";
    }

    function toggleEndDateNew(checkbox) {
        var wrap = document.getElementById("new-item-end-date-wrap");
        if (wrap) wrap.style.display = checkbox && checkbox.checked ? "block" : "none";
    }
    function toggleEndDateMenu(checkbox, taskId) {
        var wrap = document.getElementById("lifecycle-end-" + taskId);
        if (wrap) wrap.style.display = checkbox && checkbox.checked ? "block" : "none";
    }
    function setEndDateMin() {
        var start = document.getElementById("new-item-start-date");
        var end = document.getElementById("new-item-end-date");
        if (start && end) end.min = start.value;
    }
    document.getElementById("new-item-start-date") && document.getElementById("new-item-start-date").addEventListener("change", setEndDateMin);
    function createGroupInline() {
        var nameEl = document.getElementById("inline-group-name");
        var iconEl = document.getElementById("inline-group-icon");
        var selectEl = document.getElementById("new-item-group-id");
        var block = document.getElementById("inline-create-group");
        var name = (nameEl && nameEl.value) ? nameEl.value.trim() : "";
        if (!name) {
            alert("Please enter a group name.");
            return;
        }
        var icon = (iconEl && iconEl.value) ? iconEl.value.trim() : "";
        var form = new FormData();
        form.append("name", name);
        form.append("icon", icon);
        fetch("{{ url_for('group_create_inline') }}", {
            method: "POST",
            body: form,
            headers: { "X-Requested-With": "XMLHttpRequest" }
        })
        .then(function (r) { return r.json(); })
        .then(function (g) {
            var opt = document.createElement("option");
            opt.value = g.id;
            opt.textContent = g.name;
            selectEl.insertBefore(opt, selectEl.querySelector('option[value="**create**"]'));
            selectEl.value = g.id;
            block.style.display = "none";
            if (nameEl) nameEl.value = "";
            if (iconEl) iconEl.value = "";
        })
        .catch(function () { alert("Could not create group."); });
    }

    function openWidgetModal() {
        document.getElementById("widget-modal").classList.add("open");
        initWidgetModalDrag();
    }
    function closeWidgetModal() {
        document.getElementById("widget-modal").classList.remove("open");
    }
    function saveWidgetOrder() {
        var list = document.getElementById("widget-modal-list");
        var items = list.querySelectorAll(".widget-modal-item");
        var ordered = [];
        var hidden = [];
        items.forEach(function (li) {
            var id = li.getAttribute("data-widget-id");
            ordered.push(id);
            if (!li.querySelector(".widget-visibility").checked) hidden.push(id);
        });
        fetch("{{ url_for('ui_widgets') }}", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ right_panel_widgets: ordered, hidden_widgets: hidden })
        })
        .then(function (r) { return r.json(); })
        .then(function (data) { if (data && data.ok) location.reload(); });
    }
    function initWidgetModalDrag() {
        var list = document.getElementById("widget-modal-list");
        if (!list) return;
        var items = list.querySelectorAll(".widget-modal-item");
        items.forEach(function (li) {
            li.setAttribute("draggable", "true");
            li.ondragstart = function (e) {
                e.dataTransfer.setData("text/plain", li.getAttribute("data-widget-id"));
                li.classList.add("dragging");
            };
            li.ondragend = function () { li.classList.remove("dragging"); };
        });
        list.ondragover = function (e) {
            e.preventDefault();
            var dragging = list.querySelector(".dragging");
            var after = Array.from(list.querySelectorAll(".widget-modal-item")).find(function (node) {
                var rect = node.getBoundingClientRect();
                return node !== dragging && e.clientY < rect.top + rect.height / 2;
            });
            if (dragging && after && dragging !== after) list.insertBefore(dragging, after);
            else if (dragging && !after) list.appendChild(dragging);
        };
    }
    function saveNotes() {
        var ta = document.getElementById("notes-textarea");
        if (!ta) return;
        fetch("{{ url_for('ui_notes') }}", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ content: ta.value })
        })
        .then(function (r) { return r.json(); })
        .then(function (data) { if (data && data.ok) { var b = document.querySelector(".notes-save-btn"); if (b) b.textContent = "Saved"; setTimeout(function () { if (b) b.textContent = "Save"; }, 1200); } });
    }
    (function initNotesDebounce() {
        var ta = document.getElementById("notes-textarea");
        if (!ta) return;
        var debounceTimer;
        ta.addEventListener("input", function () {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(saveNotes, 500);
        });
    })();

    document.querySelectorAll(".dow-circle").forEach(function (label) {
        var cb = label.querySelector('input[type="checkbox"]');
        if (!cb) return;
        function sync() { label.classList.toggle("active", cb.checked); }
        sync();
        cb.addEventListener("change", sync);
    });

    function powerListToggle(itemId, isCompleted) {
        var msg = isCompleted ? "Undo completion?" : "Complete?";
        if (!confirm(msg)) return;
        var form = document.createElement("form");
        form.method = "POST";
        form.action = isCompleted ? "{{ url_for('power_list_undo') }}" : "{{ url_for('power_list_complete') }}";
        var inp1 = document.createElement("input");
        inp1.name = "item_id";
        inp1.value = itemId;
        inp1.type = "hidden";
        var inp2 = document.createElement("input");
        inp2.name = "date_str";
        inp2.value = "{{ today_iso }}";
        inp2.type = "hidden";
        form.appendChild(inp1);
        form.appendChild(inp2);
        document.body.appendChild(form);
        form.submit();
    }
    function openCreateModal() {
        var el = document.getElementById("create-modal");
        if (el) {
            el.classList.add("open");
            var iconInput = document.getElementById("icon-input");
            if (iconInput) {
                iconInput.focus();
            }
        }
    }

    function closeCreateModal() {
        var el = document.getElementById("create-modal");
        if (el) {
            el.classList.remove("open");
        }
    }

    function setIcon(value) {
        var input = document.getElementById("icon-input");
        if (input) {
            input.value = value;
        }
    }
</script>
</body>
</html>
"""


def _build_dashboard_context(data, display_year=None, display_month=None):
    """Build context for dashboard: sections, score, calendar, streaks. display_year/month default to today."""
    today = date.today()
    display_year = display_year or today.year
    display_month = display_month or today.month
    base_score, total_score, _ = score_day(data)
    score = base_score
    active_tasks = [t for t in data["tasks"] if t.get("active_today")]

    from storage import DEFAULT_UNASSIGNED_GROUP_ID, load_data, ensure_today
    groups_raw = get_groups()
    group_index = {g.get("id"): g for g in groups_raw if g.get("id")}
    unassigned_group = {"id": DEFAULT_UNASSIGNED_GROUP_ID, "name": "Unassigned", "icon": ""}

    def _task_sort_key(t):
        return (int(t.get("sort_order", 0)), (t.get("name") or "").lower())

    sections = []
    for gid, group in group_index.items():
        group_tasks = [t for t in active_tasks if t.get("group_id") == gid]
        group_tasks.sort(key=_task_sort_key)
        if group_tasks:
            sections.append({"group": group, "tasks": group_tasks})
    unassigned_tasks = [
        t for t in active_tasks if not t.get("group_id") or t.get("group_id") not in group_index
    ]
    unassigned_tasks.sort(key=_task_sort_key)
    if unassigned_tasks:
        sections.append({"group": unassigned_group, "tasks": unassigned_tasks})

    raw = ensure_today(load_data())
    calendar_rows = _calendar_for_month(raw, display_year, display_month)
    current_streak, longest_streak = _streaks_from_raw(raw)

    # Month nav: prev/next
    if display_month == 1:
        prev_year, prev_month = display_year - 1, 12
    else:
        prev_year, prev_month = display_year, display_month - 1
    if display_month == 12:
        next_year, next_month = display_year + 1, 1
    else:
        next_year, next_month = display_year, display_month + 1
    month_name = date(display_year, display_month, 1).strftime("%B %Y")

    today_iso = str(date.today())
    header_date_formatted = today.strftime("%A, %b %d")
    power_list_today = get_power_day(today)
    power_list_result = compute_power_result(power_list_today, False) if power_list_today else None
    power_list_has_habit = any(
        (i.get("habit_formed") for i in ((power_list_today or {}).get("items") or []))
    )

    ui = raw.get("ui") or {}
    right_panel_widgets = ui.get("right_panel_widgets") or ["daily_score", "monthly_progress", "power_list", "notes", "legend"]
    hidden_widgets = ui.get("hidden_widgets") or []
    notes_content = (ui.get("notes") or {}).get("content") or ""

    return {
        "groups": sections,
        "all_groups": groups_raw,
        "default_unassigned_id": DEFAULT_UNASSIGNED_GROUP_ID,
        "total_active": len(active_tasks),
        "score": score,
        "calendar_rows": calendar_rows,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "display_year": display_year,
        "display_month": display_month,
        "month_name": month_name,
        "prev_year": prev_year,
        "prev_month": prev_month,
        "next_year": next_year,
        "next_month": next_month,
        "today_iso": today_iso,
        "today_year": today.year,
        "today_month": today.month,
        "header_date_formatted": header_date_formatted,
        "power_list_today": power_list_today,
        "power_list_result": power_list_result,
        "power_list_has_habit": power_list_has_habit,
        "right_panel_widgets": right_panel_widgets,
        "hidden_widgets": hidden_widgets,
        "notes_content": notes_content,
    }


@app.route("/")
def home():
    data = get_summary()
    ctx = _build_dashboard_context(data)
    return render_template_string(HTML, **ctx)


@app.route("/month/<int:year>/<int:month>")
def month_view(year, month):
    if month < 1 or month > 12:
        return redirect(url_for("home"))
    data = get_summary()
    ctx = _build_dashboard_context(data, display_year=year, display_month=month)
    return render_template_string(HTML, **ctx)


@app.route("/day/<date_str>")
def day_view(date_str):
    """Read-only day view: date header, base/total score, list of active tasks and stats."""
    try:
        d = date.fromisoformat(date_str)
    except ValueError:
        return redirect(url_for("home"))
    from storage import load_data, ensure_today
    raw = ensure_today(load_data())
    rows = get_task_rows_for_date(raw, date_str)
    base_score, total_score, stats = score_day_from_rows(rows)

    group_index = {g.get("id"): g for g in raw.get("groups", []) if g.get("id")}
    tasks_for_day = []
    for t in raw.get("tasks", []):
        from tracker import is_active_on_date
        if not is_active_on_date(t, d):
            continue
        h = (t.get("history") or {}).get(date_str, {}) if date_str != str(date.today()) else None
        if date_str == str(date.today()):
            progress = t.get("progress", 0) or 0
            skipped = date_str in (t.get("skipped_dates") or [])
        else:
            progress = h.get("progress", 0) or 0 if h else 0
            skipped = (h.get("skipped") if h else False) or date_str in (t.get("skipped_dates") or [])
        goal = float(t.get("goal") or 1)
        if goal <= 0:
            goal = 1.0
        gid = t.get("group_id")
        group_name = group_index.get(gid, {}).get("name", "Unassigned") if gid else "Unassigned"
        tasks_for_day.append({
            "name": t.get("name", "Task"),
            "group_name": group_name,
            "priority": t.get("impact", "normal"),
            "progress": progress,
            "goal": goal,
            "completed": progress >= goal,
            "skipped": skipped,
        })

    display_year = d.year
    display_month = d.month
    return render_template(
        "day_view.html",
        date_str=date_str,
        base_score=base_score,
        total_score=total_score,
        stats=stats,
        tasks_for_day=tasks_for_day,
        display_year=display_year,
        display_month=display_month,
    )


# ---------- Power List ----------
@app.route("/power-list")
def power_list_setup():
    today = date.today()
    tomorrow = today + timedelta(days=1)
    today_iso = str(today)
    tomorrow_iso = str(tomorrow)
    date_str = request.args.get("date", today_iso).strip()
    try:
        selected = date.fromisoformat(date_str)
    except ValueError:
        selected = today
        date_str = today_iso
    power_day = get_power_day(selected)
    return render_template(
        "power_list_setup.html",
        today_iso=today_iso,
        tomorrow_iso=tomorrow_iso,
        selected_date=date_str,
        power_day=power_day,
    )


@app.route("/power-list/save", methods=["POST"])
def power_list_save():
    date_str = request.form.get("date", "").strip() or str(date.today())
    try:
        d = date.fromisoformat(date_str)
    except ValueError:
        return redirect(url_for("power_list_setup"))
    existing = get_power_day(d)
    if existing and existing.get("locked"):
        flash("This day is locked. You cannot edit it.", "error")
        return redirect(url_for("power_list_setup", date=date_str))
    items = [
        request.form.get("item_1", "").strip(),
        request.form.get("item_2", "").strip(),
        request.form.get("item_3", "").strip(),
        request.form.get("item_4", "").strip(),
        request.form.get("item_5", "").strip(),
    ]
    if save_power_day(d, items):
        flash("Draft saved.")
    return redirect(url_for("power_list_setup", date=date_str))


@app.route("/power-list/lock", methods=["POST"])
def power_list_lock():
    date_str = request.form.get("date", "").strip() or str(date.today())
    try:
        d = date.fromisoformat(date_str)
    except ValueError:
        return redirect(url_for("power_list_setup"))
    existing = get_power_day(d)
    if existing and existing.get("locked"):
        flash("This day is already locked.", "error")
        return redirect(url_for("power_list_setup", date=date_str))
    items = [
        request.form.get("item_1", "").strip(),
        request.form.get("item_2", "").strip(),
        request.form.get("item_3", "").strip(),
        request.form.get("item_4", "").strip(),
        request.form.get("item_5", "").strip(),
    ]
    if lock_power_day(d, items):
        flash("Locked in.")
        if d == date.today():
            return redirect(url_for("home"))
        return redirect(url_for("power_list_setup", date=date_str))
    flash("Please enter all 5 non-empty items to lock.", "error")
    return redirect(url_for("power_list_setup", date=date_str))


@app.route("/power-list/complete", methods=["POST"])
def power_list_complete():
    date_str = request.form.get("date_str", "").strip() or str(date.today())
    item_id = request.form.get("item_id", "").strip()
    try:
        d = date.fromisoformat(date_str)
    except ValueError:
        return redirect(url_for("home"))
    toggle_item_complete(d, item_id, True)
    return redirect(url_for("home"))


@app.route("/power-list/undo", methods=["POST"])
def power_list_undo():
    date_str = request.form.get("date_str", "").strip() or str(date.today())
    item_id = request.form.get("item_id", "").strip()
    try:
        d = date.fromisoformat(date_str)
    except ValueError:
        return redirect(url_for("home"))
    toggle_item_complete(d, item_id, False)
    return redirect(url_for("home"))


@app.route("/power-list/habit-formed", methods=["POST"])
def power_list_habit_formed():
    date_str = request.form.get("date_str", "").strip()
    item_id = request.form.get("item_id", "").strip()
    if not date_str or not item_id:
        return redirect(request.referrer or url_for("home"))
    try:
        d = date.fromisoformat(date_str)
    except ValueError:
        return redirect(url_for("home"))
    set_item_habit_formed(d, item_id)
    return redirect(request.referrer or url_for("home"))


@app.route("/power-list/duplicate", methods=["POST"])
def power_list_duplicate():
    from_date_str = request.form.get("from_date", "").strip()
    to_date_str = request.form.get("to_date", "").strip()
    if not from_date_str or not to_date_str:
        return redirect(url_for("power_list_setup"))
    try:
        from_d = date.fromisoformat(from_date_str)
        to_d = date.fromisoformat(to_date_str)
    except ValueError:
        return redirect(url_for("power_list_setup"))
    duplicate_power_day(from_d, to_d)
    return redirect(url_for("power_list_setup"))


@app.route("/power-list/progress")
@app.route("/power-list/progress/<int:year>/<int:month>")
def power_list_progress(year=None, month=None):
    today = date.today()
    if year is None:
        year, month = today.year, today.month
    if month < 1 or month > 12:
        return redirect(url_for("power_list_progress"))
    from storage import load_data
    data = load_data()
    pl = data.get("power_list") or {}
    days = pl.get("days") or {}
    weeks = cal_mod.monthcalendar(year, month)
    month_name = date(year, month, 1).strftime("%B %Y")
    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1
    if month == 12:
        next_year, next_month = year + 1, 1
    else:
        next_year, next_month = year, month + 1
    calendar_rows = []
    for week in weeks:
        row = []
        for day_num in week:
            if day_num == 0:
                row.append({"date_str": None, "day_num": 0, "result": None, "is_today": False})
                continue
            d_str = f"{year}-{month:02d}-{day_num:02d}"
            entry = days.get(d_str)
            d = date(year, month, day_num)
            if not entry or not entry.get("locked"):
                result = None
            else:
                result = compute_power_result(entry, d < today)
            row.append({
                "date_str": d_str,
                "day_num": day_num,
                "result": result,
                "is_today": d == today,
            })
        calendar_rows.append(row)
    win_streak = get_win_streak()
    ytd = get_ytd_stats()
    last_7 = get_last_7_win_rate()
    return render_template(
        "power_list_progress.html",
        calendar_rows=calendar_rows,
        month_name=month_name,
        year=year,
        month=month,
        prev_year=prev_year,
        prev_month=prev_month,
        next_year=next_year,
        next_month=next_month,
        win_streak=win_streak,
        ytd=ytd,
        last_7_win_rate=last_7,
    )


@app.route("/power-list/day/<date_str>")
def power_list_day_view(date_str):
    try:
        d = date.fromisoformat(date_str)
    except ValueError:
        return redirect(url_for("power_list_progress"))
    power_day = get_power_day(d)
    result = compute_power_result(power_day, d < date.today()) if power_day else None
    return render_template(
        "power_list_day.html",
        date_str=date_str,
        power_day=power_day,
        result=result,
    )


@app.route("/task/create", methods=["POST"])
def task_create():
    name = request.form["name"]
    impact = request.form.get("impact", "normal")
    icon = request.form.get("icon") or "•"
    goal = request.form.get("goal") or None
    step_size = request.form.get("step_size") or None
    from storage import DEFAULT_UNASSIGNED_GROUP_ID
    group_id = request.form.get("group_id", "").strip() or DEFAULT_UNASSIGNED_GROUP_ID
    if group_id == "**create**":
        group_id = DEFAULT_UNASSIGNED_GROUP_ID

    goal_period = request.form.get("goal_period", "daily")
    days_of_week_form = request.form.getlist("days_of_week")
    days_of_week_ints = []
    for d in days_of_week_form:
        try:
            x = int(d)
            if 0 <= x <= 6:
                days_of_week_ints.append(x)
        except (TypeError, ValueError):
            pass
    repeat_type = request.form.get("repeat_type", "daily")
    day_of_month = request.form.get("day_of_month") or None
    repeat_cfg = {
        "type": repeat_type,
        "days_of_week": days_of_week_form,
        "day_of_month": day_of_month,
    }

    start_date = request.form.get("start_date", "").strip() or str(date.today())
    end_date = None
    if request.form.get("set_end_date") and request.form.get("end_date"):
        end_date = request.form.get("end_date", "").strip()
        if end_date and end_date < start_date:
            end_date = None

    add_task(
        name=name,
        impact=impact,
        icon=icon,
        repeat=repeat_cfg,
        goal=goal,
        step_size=step_size,
        group_id=group_id,
        start_date=start_date,
        end_date=end_date,
        goal_period=goal_period if goal_period in ("daily", "weekly", "monthly", "quarterly", "yearly") else "daily",
        days_of_week=days_of_week_ints if days_of_week_ints else None,
    )
    return redirect(url_for("home"))


@app.route("/task/<task_id>/complete", methods=["POST"])
def task_complete(task_id):
    complete_task_by_id(task_id)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/uncomplete", methods=["POST"])
def task_uncomplete(task_id):
    uncomplete_task_by_id(task_id)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/skip", methods=["POST"])
def task_skip(task_id):
    # Backwards-compatible endpoint: one-way skip.
    from tracker import skip_task_today as _legacy_skip
    _legacy_skip(task_id)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/skip-toggle", methods=["POST"])
def task_skip_toggle(task_id):
    toggle_skip_today(task_id)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/set-impact", methods=["POST"])
def task_set_impact(task_id):
    impact = request.form.get("impact", "normal")
    set_task_impact(task_id, impact)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/set-group", methods=["POST"])
def task_set_group_route(task_id):
    from storage import DEFAULT_UNASSIGNED_GROUP_ID
    group_id = request.form.get("group_id", "").strip() or DEFAULT_UNASSIGNED_GROUP_ID
    if group_id == "**create**":
        group_id = DEFAULT_UNASSIGNED_GROUP_ID
    set_task_group(task_id, group_id)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/set-lifecycle", methods=["POST"])
def task_set_lifecycle_route(task_id):
    start_date = request.form.get("start_date", "").strip() or str(date.today())
    end_date = None
    if request.form.get("set_end_date") and request.form.get("end_date"):
        end_date = request.form.get("end_date", "").strip()
        if end_date and end_date < start_date:
            end_date = None
    set_task_lifecycle(task_id, start_date, end_date)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/set-repeat", methods=["POST"])
def task_set_repeat(task_id):
    repeat_type = request.form.get("repeat_type", "none")
    days_of_week = request.form.getlist("days_of_week")
    day_of_month = request.form.get("day_of_month") or None
    set_task_repeat(task_id, repeat_type, days_of_week=days_of_week, day_of_month=day_of_month)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/set-frequency", methods=["POST"])
def task_set_frequency(task_id):
    goal_period = request.form.get("goal_period", "daily")
    days_of_week = request.form.getlist("days_of_week")
    days_ints = []
    for d in days_of_week:
        try:
            x = int(d)
            if 0 <= x <= 6:
                days_ints.append(x)
        except (TypeError, ValueError):
            pass
    set_task_goal_period_and_days(task_id, goal_period, days_ints if days_ints else None)
    return redirect(request.referrer or url_for("home"))


@app.route("/task/<task_id>/increment", methods=["POST"])
def task_increment(task_id):
    increment_task(task_id)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/decrement", methods=["POST"])
def task_decrement(task_id):
    decrement_task(task_id)
    return redirect(request.referrer or url_for("home"))


@app.route("/reorder", methods=["POST"])
def reorder():
    try:
        payload = request.get_json(force=True, silent=True) or {}
        group_id = (payload.get("group_id") or "").strip()
        ordered_ids = payload.get("ordered_ids") or []
        if not group_id or not isinstance(ordered_ids, list):
            return jsonify({"ok": False}), 400
        ordered_ids = [str(x) for x in ordered_ids]
        reorder_tasks(group_id, ordered_ids)
        return jsonify({"ok": True})
    except Exception:
        return jsonify({"ok": False}), 400


@app.route("/ui/widgets", methods=["POST"])
def ui_widgets():
    from storage import load_data, save_data
    try:
        payload = request.get_json(force=True, silent=True) or {}
        widgets = payload.get("right_panel_widgets")
        hidden = payload.get("hidden_widgets")
        if not isinstance(widgets, list) or not isinstance(hidden, list):
            return jsonify({"ok": False}), 400
        data = load_data()
        ui = data.get("ui") or {}
        ui["right_panel_widgets"] = widgets
        ui["hidden_widgets"] = hidden
        data["ui"] = ui
        save_data(data)
        return jsonify({"ok": True})
    except Exception:
        return jsonify({"ok": False}), 400


@app.route("/ui/notes", methods=["POST"])
def ui_notes():
    from storage import load_data, save_data
    try:
        payload = request.get_json(force=True, silent=True) or request.form
        content = payload.get("content", "")
        if not isinstance(content, str):
            content = ""
        data = load_data()
        ui = data.get("ui") or {}
        notes = ui.get("notes") or {}
        notes["content"] = content
        ui["notes"] = notes
        data["ui"] = ui
        save_data(data)
        return jsonify({"ok": True})
    except Exception:
        return jsonify({"ok": False}), 400


@app.route("/task/<task_id>/set-metrics", methods=["POST"])
def task_set_metrics(task_id):
    goal = request.form.get("goal")
    step_size = request.form.get("step_size")
    set_task_metrics(task_id, goal, step_size)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/progress-save", methods=["POST"])
def task_progress_save(task_id):
    # Alias route for progress editing from the menu.
    goal = request.form.get("goal")
    step_size = request.form.get("step_size")
    set_task_metrics(task_id, goal, step_size)
    return redirect(url_for("home"))


@app.route("/task/<task_id>/delete", methods=["POST"])
def task_delete(task_id):
    delete_task_by_id(task_id)
    return redirect(url_for("home"))


@app.route("/history")
def history_view():
    from datetime import timedelta
    import json
    from pathlib import Path
    from storage import DATA_FILE

    # Load raw data to inspect full history/skips.
    if DATA_FILE.exists():
        raw = json.loads(DATA_FILE.read_text())
    else:
        raw = {"tasks": [], "date": str(date.today())}

    today = date.today()
    days = []
    detail_date = request.args.get("date") or str(today)

    for offset in range(29, -1, -1):
        d = today - timedelta(days=offset)
        d_str = str(d)
        label = d.strftime("%d")

        status = "none"
        any_completed = False
        any_partial = False
        any_skipped = False
        any_missed_hi = False

        for t in raw.get("tasks", []):
            history = t.get("history") or {}
            h = history.get(d_str)
            goal = t.get("goal") or 1
            try:
                goal = float(goal)
            except (TypeError, ValueError):
                goal = 1.0
            progress = 0.0
            if h:
                progress = h.get("progress", 0) or 0
            try:
                progress = float(progress)
            except (TypeError, ValueError):
                progress = 0.0

            skipped = d_str in (t.get("skipped_dates") or [])
            completed = bool(h.get("completed")) if h else progress >= goal

            if skipped:
                any_skipped = True
            elif completed:
                any_completed = True
            elif progress > 0:
                any_partial = True
                if t.get("impact") == "high":
                    any_missed_hi = True
            else:
                # No progress: if high-impact and day is today or in the past with no completion/skip,
                # treat as missed.
                if d <= today and t.get("impact") == "high":
                    any_missed_hi = True

        if any_missed_hi:
            status = "red"
        elif any_completed:
            status = "green"
        elif any_partial:
            status = "yellow"
        elif any_skipped:
            status = "gray"
        else:
            status = "none"

        days.append({
            "date": d_str,
            "label": label,
            "status": status,
            "is_today": d_str == str(today),
        })

    # Build detail list for the selected date.
    detail_tasks = []
    for t in raw.get("tasks", []):
        history = t.get("history") or {}
        h = history.get(detail_date, {})
        goal = t.get("goal") or 1
        try:
            goal = float(goal)
        except (TypeError, ValueError):
            goal = 1.0
        progress = h.get("progress", 0) or 0
        try:
            progress = float(progress)
        except (TypeError, ValueError):
            progress = 0.0
        skipped = detail_date in (t.get("skipped_dates") or [])
        completed = bool(h.get("completed")) if h else progress >= goal
        if skipped:
            status = "Skipped"
        elif completed:
            status = "Completed"
        elif progress > 0:
            status = "Partial"
        else:
            status = "No progress"
        detail_tasks.append({
            "name": t.get("name", ""),
            "impact": t.get("impact", "normal"),
            "goal": goal,
            "progress": progress,
            "status": status,
        })

    history_html = Path(__file__).parent / "history_template.html"
    template_source = history_html.read_text()
    return render_template_string(
        template_source,
        days=days,
        selected_date=detail_date,
        detail_tasks=detail_tasks,
    )


def _base_from_score(entry):
    """Normalize daily_scores entry to base (0-100 int). Handles dict {base, total} or legacy int."""
    if entry is None:
        return 0
    if isinstance(entry, dict):
        return entry.get("base", 0)
    return int(entry) if isinstance(entry, (int, float)) else 0


def _total_from_score(entry):
    """Get total score from daily_scores entry (may exceed 100)."""
    if entry is None:
        return 0.0
    if isinstance(entry, dict):
        return float(entry.get("total", entry.get("base", 0)))
    return float(entry)


def _calendar_for_month(raw, year, month):
    """Build calendar grid for given month. Mon-Sun, 7 cols. Cell: date_str, day_num, base, total, stats, date_formatted, is_today, is_filler, is_full, has_extra."""
    today = date.today()
    daily_scores = raw.get("daily_scores") or {}
    daily_stats = raw.get("daily_stats") or {}
    weeks = cal_mod.monthcalendar(year, month)
    month_abbr = date(year, month, 1).strftime("%b")
    rows = []
    for week in weeks:
        row = []
        for day_idx, day_num in enumerate(week):
            if day_num == 0:
                row.append({"date_str": None, "day_num": 0, "base": 0, "total": 0.0, "completed_count": 0, "active_count": 0, "high_completed_count": 0, "date_formatted": "", "is_today": False, "is_filler": True, "is_full": False, "has_extra": False})
                continue
            date_str = f"{year}-{month:02d}-{day_num:02d}"
            d = date(year, month, day_num)
            date_formatted = f"{month_abbr} {day_num}, {year}"
            entry = daily_scores.get(date_str)
            stats = daily_stats.get(date_str, {})
            if entry is None:
                rows_for_date = get_task_rows_for_date(raw, date_str)
                base, total, stats = score_day_from_rows(rows_for_date)
                entry = {"base": base, "total": total}
            base = _base_from_score(entry)
            total = _total_from_score(entry)
            completed_count = stats.get("completed_count", 0)
            active_count = stats.get("active_count", 0)
            high_completed_count = stats.get("high_completed_count", 0)
            row.append({
                "date_str": date_str,
                "day_num": day_num,
                "base": base,
                "total": total,
                "completed_count": completed_count,
                "active_count": active_count,
                "high_completed_count": high_completed_count,
                "date_formatted": date_formatted,
                "is_today": d == today,
                "is_filler": False,
                "is_full": base == 100,
                "has_extra": total > 100,
            })
        rows.append(row)
    return rows


def _streaks_from_raw(raw):
    """Compute (current_streak, longest_streak) using base score only."""
    today_str = str(date.today())
    daily_scores = raw.get("daily_scores") or {}
    sorted_dates = sorted(daily_scores.keys(), reverse=True)
    current_streak = 0
    for d_str in sorted_dates:
        if d_str > today_str:
            continue
        b = _base_from_score(daily_scores.get(d_str))
        if b != 100:
            break
        current_streak += 1
        if d_str == today_str:
            break
        # go to "yesterday" - we're iterating reverse, so next is yesterday
    # Longest streak: consecutive calendar days with base 100
    longest_streak = 0
    run = 0
    prev_date = None
    for d_str in sorted_dates:
        b = _base_from_score(daily_scores.get(d_str))
        if b != 100:
            run = 0
            prev_date = None
            continue
        try:
            d_parsed = date.fromisoformat(d_str)
        except (ValueError, TypeError):
            run = 1
            longest_streak = max(longest_streak, 1)
            prev_date = d_str
            continue
        if prev_date is None or (prev_date - d_parsed).days == 1:
            run += 1
            longest_streak = max(longest_streak, run)
        else:
            run = 1
        prev_date = d_parsed
    return (current_streak, longest_streak)


@app.route("/progress")
def progress_view():
    """Progress page: timeline of daily scores and summary stats (streaks, average, etc.)."""
    from storage import load_data, save_data, ensure_today
    raw = ensure_today(load_data())

    today = date.today()
    today_str = str(today)

    # Earliest date from task history and daily_scores
    all_dates = set()
    for t in raw.get("tasks", []):
        for d in (t.get("history") or {}).keys():
            all_dates.add(d)
    for d in (raw.get("daily_scores") or {}).keys():
        all_dates.add(d)
    if not all_dates:
        all_dates = {today_str}
    try:
        earliest = min(d for d in all_dates if len(d) == 10)
    except ValueError:
        earliest = today_str

    offset = request.args.get("offset", type=int) or 0
    page_size = 60
    # Build list of dates from today backwards
    days_list = []
    d = today
    count = 0
    while count < offset + page_size:
        d_str = str(d)
        if d_str < earliest:
            break
        days_list.append(d_str)
        count += 1
        d = d - timedelta(days=1)
        if d_str == earliest:
            break

    # For each day get score and stats (backfill if missing)
    daily_scores = raw.get("daily_scores") or {}
    daily_stats = raw.get("daily_stats") or {}
    for d_str in days_list:
        if d_str not in daily_scores or d_str not in daily_stats:
            rows = get_task_rows_for_date(raw, d_str)
            base, total, stats = score_day_from_rows(rows)
            daily_scores[d_str] = {"base": base, "total": total}
            daily_stats[d_str] = stats
            raw["daily_scores"] = daily_scores
            raw["daily_stats"] = daily_stats
    # Persist backfilled data
    save_data(raw)

    # Build timeline rows for template (display base score)
    timeline = []
    for d_str in days_list:
        timeline.append({
            "date": d_str,
            "score": _base_from_score(daily_scores.get(d_str, 0)),
            "stats": daily_stats.get(d_str, {}),
            "is_today": d_str == today_str,
        })

    # Summary stats from daily_scores (use base for streaks and counts)
    scores_by_date = raw.get("daily_scores") or {}
    sorted_dates = sorted(scores_by_date.keys(), reverse=True)
    scores_list = [_base_from_score(scores_by_date[d]) for d in sorted_dates]
    total_days = len(scores_list)
    total_completed = sum(1 for s in scores_list if s == 100)
    avg_score = round(sum(scores_list) / total_days, 1) if total_days else 0
    best_score = max(scores_list) if scores_list else 0
    worst_score = min(scores_list) if scores_list else 0
    last_7 = scores_list[:7]
    last_7_avg = round(sum(last_7) / len(last_7), 1) if last_7 else 0

    # Current streak: consecutive days with base 100 ending today
    current_streak = 0
    for d_str in days_list:
        s = _base_from_score(daily_scores.get(d_str, 0))
        if s != 100:
            break
        current_streak += 1

    # Longest streak: max consecutive calendar days with base score 100
    longest_streak = 0
    run = 0
    prev_date = None
    for d in sorted_dates:
        if _base_from_score(scores_by_date.get(d)) != 100:
            run = 0
            prev_date = None
            continue
        try:
            d_parsed = date.fromisoformat(d)
        except (ValueError, TypeError):
            prev_date = d
            run = 1
            longest_streak = max(longest_streak, 1)
            continue
        if prev_date is None or (prev_date - d_parsed).days == 1:
            run += 1
            longest_streak = max(longest_streak, run)
        else:
            run = 1
        prev_date = d_parsed

    summary = {
        "longest_streak": longest_streak,
        "current_streak": current_streak,
        "total_days_completed": total_completed,
        "average_score": avg_score,
        "best_score": best_score,
        "worst_score": worst_score,
        "last_7_avg": last_7_avg,
        "total_days": total_days,
    }
    has_more = len(days_list) == page_size and str(today - timedelta(days=offset + page_size)) >= earliest
    next_offset = offset + page_size if has_more else None

    PROGRESS_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Progress · Apex One</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600&family=Orbitron:wght@500;600&display=swap" rel="stylesheet">
    <style>
        :root { --bg: #020617; --accent: #22d3ee; --accent-strong: #38bdf8; --text: #e5e7eb; --muted: #6b7280; --border: rgba(148, 163, 184, 0.3); --success: #4ade80; }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { min-height: 100vh; font-family: "Space Grotesk", system-ui, sans-serif; background: radial-gradient(circle at top left, rgba(56,189,248,0.18), transparent 55%), var(--bg); color: var(--text); }
        .app-layout { display: flex; min-height: 100vh; width: 100%; max-width: 1200px; margin: 0 auto; }
        .left-nav { width: 160px; flex-shrink: 0; padding: 24px 12px; border-right: 1px solid rgba(148,163,184,0.25); background: radial-gradient(circle at top left, rgba(15,23,42,0.95), rgba(15,23,42,0.85)); }
        .nav-item { display: block; padding: 10px 12px; margin-bottom: 4px; border-radius: 12px; color: var(--muted); text-decoration: none; font-size: 12px; letter-spacing: 0.12em; text-transform: uppercase; }
        .nav-item:hover { color: var(--accent-strong); background: rgba(34,211,238,0.1); }
        .nav-item.active { color: var(--accent-strong); background: rgba(34,211,238,0.15); }
        .main-content { flex: 1; padding: 24px 16px; }
        .progress-frame { max-width: 720px; margin: 0 auto; }
        .progress-title { font-family: Orbitron, sans-serif; font-size: 18px; letter-spacing: 0.2em; text-transform: uppercase; margin-bottom: 20px; color: var(--accent-strong); }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 12px; margin-bottom: 24px; }
        .stat-box { padding: 12px 14px; border-radius: 14px; border: 1px solid var(--border); background: rgba(15,23,42,0.9); }
        .stat-box .label { font-size: 10px; letter-spacing: 0.16em; text-transform: uppercase; color: var(--muted); margin-bottom: 4px; }
        .stat-box .value { font-size: 20px; font-weight: 600; color: var(--success); }
        .timeline { display: flex; flex-direction: column; gap: 8px; }
        .day-row { display: flex; align-items: center; justify-content: space-between; padding: 10px 14px; border-radius: 12px; border: 1px solid rgba(51,65,85,0.9); background: rgba(15,23,42,0.9); font-size: 12px; }
        .day-row.today { border-color: var(--accent-strong); box-shadow: 0 0 20px rgba(56,189,248,0.3); }
        .day-row .date { font-weight: 500; }
        .day-row .score { font-weight: 600; color: var(--success); }
        .day-row .meta { font-size: 11px; color: var(--muted); }
        .load-more { margin-top: 16px; text-align: center; }
        .load-more a { color: var(--accent-strong); text-decoration: none; font-size: 12px; }
    </style>
</head>
<body>
<div class="app-layout">
    <nav class="left-nav">
        <a href="{{ url_for('home') }}" class="nav-item">Dashboard</a>
        <a href="{{ url_for('progress_view') }}" class="nav-item active">Progress</a>
    </nav>
    <main class="main-content">
        <div class="progress-frame">
            <div class="progress-title">Progress · Last 30 days & beyond</div>
            <div class="stats-grid">
                <div class="stat-box"><div class="label">Current streak</div><div class="value">{{ summary.current_streak }}</div></div>
                <div class="stat-box"><div class="label">Longest streak</div><div class="value">{{ summary.longest_streak }}</div></div>
                <div class="stat-box"><div class="label">Days at 100</div><div class="value">{{ summary.total_days_completed }}</div></div>
                <div class="stat-box"><div class="label">Average score</div><div class="value">{{ summary.average_score }}</div></div>
                <div class="stat-box"><div class="label">Best</div><div class="value">{{ summary.best_score }}</div></div>
                <div class="stat-box"><div class="label">Last 7 avg</div><div class="value">{{ summary.last_7_avg }}</div></div>
            </div>
            <div class="timeline">
                {% for row in timeline %}
                <div class="day-row {% if row.is_today %}today{% endif %}">
                    <span class="date">{{ row.date }}</span>
                    <span class="score">{{ row.score }}/100</span>
                    <span class="meta">done {{ row.stats.completed_count|default(0) }}/{{ row.stats.active_count|default(0) }} · skipped {{ row.stats.skipped_count|default(0) }} · missed hi {{ row.stats.missed_high_count|default(0) }}</span>
                </div>
                {% endfor %}
            </div>
            {% if next_offset is not none %}
            <div class="load-more"><a href="{{ url_for('progress_view', offset=next_offset) }}">Load more</a></div>
            {% endif %}
        </div>
    </main>
</div>
</body>
</html>
"""
    return render_template_string(
        PROGRESS_HTML,
        timeline=timeline,
        summary=summary,
        next_offset=next_offset,
    )


@app.route("/groups")
def groups_view():
    groups = get_groups()
    # Identify the unassigned group using the well-known id if present.
    from storage import DEFAULT_UNASSIGNED_GROUP_ID

    enriched = []
    for g in groups:
        enriched.append(
            {
                "id": g.get("id"),
                "name": g.get("name", ""),
                "icon": g.get("icon", ""),
                "is_unassigned": g.get("id") == DEFAULT_UNASSIGNED_GROUP_ID,
            }
        )
    from pathlib import Path

    tpl_path = Path(__file__).parent / "groups_template.html"
    tpl = tpl_path.read_text()
    return render_template_string(tpl, groups=enriched)


@app.route("/group/create", methods=["POST"])
def group_create():
    name = request.form.get("name", "").strip()
    icon = request.form.get("icon", "").strip()
    if name:
        create_group(name=name, icon=icon)
    return redirect(url_for("groups_view"))


@app.route("/group/create-inline", methods=["POST"])
def group_create_inline():
    """Create a group and return JSON {id, name, icon} for inline modal use."""
    name = request.form.get("name", "").strip()
    icon = request.form.get("icon", "").strip()
    if not name:
        return jsonify({"error": "name required"}), 400
    group = create_group(name=name, icon=icon)
    return jsonify({"id": group["id"], "name": group["name"], "icon": group.get("icon", "")})


@app.route("/group/<group_id>/rename", methods=["POST"])
def group_rename(group_id):
    name = request.form.get("name", "").strip()
    if name:
        rename_group(group_id, name)
    return redirect(url_for("groups_view"))


@app.route("/group/<group_id>/delete", methods=["POST"])
def group_delete(group_id):
    from storage import DEFAULT_UNASSIGNED_GROUP_ID
    if group_id != DEFAULT_UNASSIGNED_GROUP_ID:
        delete_group(group_id)
    return redirect(url_for("groups_view"))


if __name__ == "__main__":
    app.run(debug=True)