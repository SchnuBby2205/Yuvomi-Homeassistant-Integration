"""Config Flow: URL + API-Token abfragen und testen."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import YuvomiAuthError, YuvomiClient, YuvomiError
from .const import DOMAIN


class YuvomiConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].rstrip("/")
            self._async_abort_entries_match({CONF_URL: url})
            client = YuvomiClient(async_get_clientsession(self.hass), url, user_input[CONF_API_KEY])
            try:
                await client.get_tasks()
            except YuvomiAuthError:
                errors["base"] = "invalid_auth"
            except YuvomiError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title="Yuvomi",
                    data={CONF_URL: url, CONF_API_KEY: user_input[CONF_API_KEY]},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_URL): str, vol.Required(CONF_API_KEY): str}
            ),
            errors=errors,
        )
