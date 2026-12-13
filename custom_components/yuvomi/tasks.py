"""Reine Logik (ohne HA-Abhängigkeit): API-Antwort -> flache Eintragsliste."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from .const import SUBTASK_SEP


def _parse_ts(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def build_entries(
    tasks: list[dict[str, Any]], now: datetime, done_visible_days: int | None
) -> list[dict[str, Any]]:
    """Macht aus der Yuvomi-Liste eine flache Liste inkl. Unteraufgaben.

    Jeder Eintrag bekommt:
      _parent  – ID der Hauptaufgabe (None bei Hauptaufgaben)
      _display – Titel, wie er in HA angezeigt wird ("Haupt › Unter")
    """
    entries: list[dict[str, Any]] = []
    for task in tasks:
        if task.get("parent_task_id") or task.get("archived_at"):
            continue
        if task.get("status") == "done" and done_visible_days is not None:
            ts = _parse_ts(task.get("updated_at"))
            if ts is not None and now - ts > timedelta(days=done_visible_days):
                continue

        title = task.get("title") or f"Aufgabe {task.get('id')}"
        main = {k: v for k, v in task.items() if k != "subtasks"}
        main["_parent"] = None
        main["_display"] = title
        entries.append(main)

        for sub in task.get("subtasks") or []:
            if not isinstance(sub, dict) or sub.get("id") is None:
                continue
            sub_title = sub.get("title") or f"Unteraufgabe {sub['id']}"
            entry = dict(sub)
            entry["_parent"] = task.get("id")
            entry["_display"] = f"{title}{SUBTASK_SEP}{sub_title}"
            entries.append(entry)
    return entries
