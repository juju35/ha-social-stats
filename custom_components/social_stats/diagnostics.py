"""Diagnostics for Social Stats: the config entry and the last counts, without keys or tokens."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_ACCESS_TOKEN, CONF_API_KEY
from homeassistant.core import HomeAssistant

from .const import CONF_CLIENT_KEY, CONF_CLIENT_SECRET, CONF_REFRESH_TOKEN
from .coordinator import SocialConfigEntry

TO_REDACT = {CONF_API_KEY, CONF_ACCESS_TOKEN, CONF_CLIENT_KEY, CONF_CLIENT_SECRET, CONF_REFRESH_TOKEN, "avatar"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: SocialConfigEntry) -> dict[str, Any]:
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(
            {"data": dict(entry.data), "options": dict(entry.options), "unique_id": entry.unique_id}, TO_REDACT
        ),
        "coordinator": {
            "platform": coordinator.platform,
            "update_interval": str(coordinator.update_interval),
            "last_update_success": coordinator.last_update_success,
            "last_error": str(coordinator.last_error) if coordinator.last_error else None,
            "account": async_redact_data(coordinator.data or {}, TO_REDACT),
        },
    }
