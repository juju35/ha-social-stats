"""Base entity of the Social Stats integration: one service device per account."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, PLATFORM_NAMES
from .coordinator import SocialCoordinator


class SocialEntity(CoordinatorEntity[SocialCoordinator]):
    """An entity of an account, attached to its device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SocialCoordinator, key: str, translation_key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        data = coordinator.data or {}
        self._attr_translation_key = translation_key
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            name=entry.title,
            manufacturer=PLATFORM_NAMES[coordinator.platform],
            model=data.get("username") or None,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=data.get("url") or None,
        )
