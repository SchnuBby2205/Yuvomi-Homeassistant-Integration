"""DataUpdateCoordinator: holt die Aufgaben regelmäßig von Yuvomi."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import YuvomiAuthError, YuvomiClient, YuvomiError
from .const import DONE_VISIBLE_DAYS, DOMAIN, SCAN_INTERVAL_SECONDS
from .tasks import build_entries

_LOGGER = logging.getLogger(__name__)


class YuvomiCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: YuvomiClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self.client = client

    async def _async_update_data(self) -> list[dict[str, Any]]:
        try:
            tasks = await self.client.get_tasks()
        except YuvomiAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except YuvomiError as err:
            raise UpdateFailed(str(err)) from err
        return build_entries(tasks, dt_util.utcnow(), DONE_VISIBLE_DAYS)
