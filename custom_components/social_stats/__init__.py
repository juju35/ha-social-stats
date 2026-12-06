"""The Social Stats integration: followers and counts of YouTube, Instagram and TikTok accounts."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import Event, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_CONFIG_ENTRY_ID,
    CARD_FILENAME,
    DOMAIN,
    FRONTEND_URL,
    MIN_MANUAL_REFRESH,
    SERVICE_REFRESH,
)
from .coordinator import SocialConfigEntry, SocialCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR]
CARD_PATH = Path(__file__).parent / "frontend" / CARD_FILENAME
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
REFRESH_SCHEMA = vol.Schema({vol.Optional(ATTR_CONFIG_ENTRY_ID): vol.Any(cv.string, [cv.string])})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the Lovelace cards and register the refresh service once."""
    await hass.http.async_register_static_paths([StaticPathConfig(FRONTEND_URL, str(CARD_PATH.parent), True)])
    await _async_register_card(hass)

    async def refresh(call: ServiceCall) -> None:
        # async_refresh (not async_request_refresh): the service returns once the counts are actually fetched.
        wanted = call.data.get(ATTR_CONFIG_ENTRY_ID)
        ids = {wanted} if isinstance(wanted, str) else set(wanted or [])
        entries = [e for e in _loaded_entries(hass) if not ids or e.entry_id in ids]
        if not entries:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_account")
        now = dt_util.utcnow()
        failed: list[str] = []
        for entry in entries:
            coordinator = entry.runtime_data
            last = coordinator.last_manual_refresh
            # Throttled: fetched moments ago. Every user may call it, so a looping automation or repeated taps cannot
            # spend the platform's quota.
            if last is not None and now - last < MIN_MANUAL_REFRESH:
                continue
            coordinator.last_manual_refresh = now
            await coordinator.async_refresh()
            error = coordinator.last_error if coordinator.last_update_success else coordinator.last_exception
            if not coordinator.last_update_success or error:
                failed.append(f"{entry.title}: {error}")
        if failed:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="refresh_failed",
                translation_placeholders={"error": "; ".join(failed)},
            )

    hass.services.async_register(DOMAIN, SERVICE_REFRESH, refresh, REFRESH_SCHEMA)
    return True


async def _async_register_card(hass: HomeAssistant) -> None:
    """Add the cards to the dashboard resources. The file hash in the URL makes browsers fetch them after an update."""
    digest = await hass.async_add_executor_job(
        lambda: hashlib.md5(CARD_PATH.read_bytes(), usedforsecurity=False).hexdigest()[:8]
    )
    base_url = f"{FRONTEND_URL}/{CARD_FILENAME}"
    url = f"{base_url}?v={digest}"

    async def register(_event: Event | None = None) -> None:
        resources, mode = _lovelace_resources(hass.data.get("lovelace"))
        if resources is None or mode != "storage":
            # Dashboards in YAML mode: resources can't be edited, load the cards on every page.
            add_extra_js_url(hass, url)
            return
        try:
            if not resources.loaded:
                await resources.async_load()
                resources.loaded = True
            existing = [item for item in resources.async_items() if item.get("url", "").split("?")[0] == base_url]
            if not existing:
                await resources.async_create_item({"res_type": "module", "url": url})
                _LOGGER.info("Social Stats cards added to dashboard resources: %s", url)
            elif existing[0].get("url") != url:
                await resources.async_update_item(existing[0]["id"], {"res_type": "module", "url": url})
                _LOGGER.info("Social Stats cards resource updated: %s", url)
            for duplicate in existing[1:]:
                await resources.async_delete_item(duplicate["id"])
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning(
                "Could not add the Social Stats cards to dashboard resources (%s). Add %s manually "
                "in Settings > Dashboards > Resources (JavaScript module)",
                err,
                url,
            )
            add_extra_js_url(hass, url)

    if hass.is_running:
        await register()
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, register)


def _lovelace_resources(lovelace: Any) -> tuple[Any, str]:
    """Lovelace resources collection and its mode, whatever the Home Assistant version.

    hass.data["lovelace"] is a dict before 2025.2, then a dataclass whose `mode` field became `resource_mode` in 2026.2.
    """
    if isinstance(lovelace, dict):
        return lovelace.get("resources"), lovelace.get("resource_mode", lovelace.get("mode", "storage"))
    return getattr(lovelace, "resources", None), getattr(
        lovelace, "resource_mode", getattr(lovelace, "mode", "storage")
    )


async def async_setup_entry(hass: HomeAssistant, entry: SocialConfigEntry) -> bool:
    coordinator = SocialCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    options = dict(entry.options)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def _async_options_updated(hass: HomeAssistant, entry: SocialConfigEntry) -> None:
        # The coordinator also stores renewed tokens in the entry's data: only a change of the options reloads it.
        if dict(entry.options) != options:
            await hass.config_entries.async_reload(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SocialConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _loaded_entries(hass: HomeAssistant) -> list[SocialConfigEntry]:
    return [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
