"""To-do-Entität für Yuvomi-Aufgaben inkl. Unteraufgaben."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import Any

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import YuvomiError
from .const import SUBTASK_SEP
from .coordinator import YuvomiCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([YuvomiTodoList(entry.runtime_data, entry)])


def _due_from_task(task: dict[str, Any]) -> date | datetime | None:
    raw = task.get("due_date")
    if not raw or not isinstance(raw, str):
        return None
    try:
        day = date.fromisoformat(raw[:10])
    except ValueError:
        return None
    raw_time = task.get("due_time")
    if raw_time:
        try:
            return datetime.combine(
                day, time.fromisoformat(raw_time[:5]), tzinfo=dt_util.DEFAULT_TIME_ZONE
            )
        except ValueError:
            pass
    return day


def _due_to_fields(due: date | datetime | None) -> tuple[str | None, str | None]:
    """(due_date, due_time) für die API."""
    if due is None:
        return None, None
    if isinstance(due, datetime):
        local = dt_util.as_local(due)
        return local.date().isoformat(), local.strftime("%H:%M")
    return due.isoformat(), None


class YuvomiTodoList(CoordinatorEntity[YuvomiCoordinator], TodoListEntity):
    _attr_has_entity_name = False
    _attr_name = "Yuvomi Aufgaben"
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DUE_DATE_ON_ITEM
        | TodoListEntityFeature.SET_DUE_DATETIME_ON_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(self, coordinator: YuvomiCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_tasks"

    @property
    def todo_items(self) -> list[TodoItem]:
        items: list[TodoItem] = []
        for t in self.coordinator.data or []:
            items.append(
                TodoItem(
                    uid=str(t["id"]),
                    summary=t["_display"],
                    status=(
                        TodoItemStatus.COMPLETED
                        if t.get("status") == "done"
                        else TodoItemStatus.NEEDS_ACTION
                    ),
                    due=_due_from_task(t),
                    description=t.get("description") or None,
                )
            )
        return items

    def _find(self, uid: str) -> dict[str, Any] | None:
        return next((t for t in self.coordinator.data or [] if str(t["id"]) == uid), None)

    async def _call(self, coro) -> None:
        try:
            await coro
        except YuvomiError as err:
            raise HomeAssistantError(f"Yuvomi: {err}") from err

    async def async_create_todo_item(self, item: TodoItem) -> None:
        fields: dict[str, Any] = {"title": item.summary}
        due_date, due_time = _due_to_fields(item.due)
        if due_date:
            fields["due_date"] = due_date
        if due_time:
            fields["due_time"] = due_time
        if item.description:
            fields["description"] = item.description
        await self._call(self.coordinator.client.create_task(fields))
        await self.coordinator.async_request_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        current = self._find(item.uid)
        if current is None:
            raise HomeAssistantError(f"Yuvomi-Aufgabe {item.uid} nicht gefunden")
        task_id = int(item.uid)
        is_sub = current["_parent"] is not None

        changes: dict[str, Any] = {}

        if item.summary and item.summary != current["_display"]:
            new_title = item.summary
            if is_sub and SUBTASK_SEP in new_title:
                new_title = new_title.split(SUBTASK_SEP, 1)[1]
            changes["title"] = new_title

        if not is_sub:
            new_date, new_time = _due_to_fields(item.due)
            cur_date = (current.get("due_date") or "")[:10] or None
            cur_time = (current.get("due_time") or "")[:5] or None
            if (new_date, new_time) != (cur_date, cur_time):
                changes["due_date"] = new_date
                changes["due_time"] = new_time
            if (item.description or None) != (current.get("description") or None):
                changes["description"] = item.description or ""

        if changes:
            await self._call(self.coordinator.client.update_task(task_id, changes))

        want_done = item.status == TodoItemStatus.COMPLETED
        is_done = current.get("status") == "done"
        if want_done != is_done:
            await self._call(
                self.coordinator.client.set_status(task_id, "done" if want_done else "open")
            )
        await self.coordinator.async_request_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        for uid in uids:
            await self._call(self.coordinator.client.delete_task(int(uid)))
        await self.coordinator.async_request_refresh()
