"""Minimaler Client für die Yuvomi-REST-API (/api/v1)."""
from __future__ import annotations

import asyncio
from typing import Any

import aiohttp


class YuvomiError(Exception):
    """Allgemeiner API-Fehler."""


class YuvomiAuthError(YuvomiError):
    """Token ungültig oder Scope fehlt."""


class YuvomiClient:
    def __init__(self, session: aiohttp.ClientSession, base_url: str, token: str) -> None:
        self._session = session
        self._base = base_url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}"}

    async def _request(self, method: str, path: str, json: Any = None) -> Any:
        url = f"{self._base}/api/v1{path}"
        try:
            async with self._session.request(
                method,
                url,
                headers=self._headers,
                json=json,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status in (401, 403):
                    raise YuvomiAuthError(f"{resp.status} bei {method} {path}")
                if resp.status >= 400:
                    text = await resp.text()
                    raise YuvomiError(f"{resp.status} bei {method} {path}: {text[:300]}")
                if resp.status == 204:
                    return None
                return await resp.json(content_type=None)
        except asyncio.TimeoutError as err:
            raise YuvomiError(f"Timeout bei {method} {path}") from err
        except aiohttp.ClientError as err:
            raise YuvomiError(str(err)) from err

    async def get_tasks(self) -> list[dict[str, Any]]:
        data = await self._request("GET", "/tasks")
        if isinstance(data, dict):
            data = data.get("data", data.get("tasks", []))
        return [t for t in (data or []) if isinstance(t, dict)]

    async def create_task(self, fields: dict[str, Any]) -> Any:
        return await self._request("POST", "/tasks", json=fields)

    async def update_task(self, task_id: int, fields: dict[str, Any]) -> Any:
        return await self._request("PUT", f"/tasks/{task_id}", json=fields)

    async def set_status(self, task_id: int, status: str) -> Any:
        return await self._request("PATCH", f"/tasks/{task_id}/status", json={"status": status})

    async def delete_task(self, task_id: int) -> Any:
        return await self._request("DELETE", f"/tasks/{task_id}")
