"""Sensors of an account: its followers and the other counts its platform gives."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    PLATFORM_STATS,
    PLATFORM_YOUTUBE,
    STAT_FOLLOWERS,
    STAT_FOLLOWING,
    STAT_LIKES,
    STAT_POSTS,
    STAT_VIEWS,
)
from .coordinator import SocialConfigEntry, SocialCoordinator
from .entity import SocialEntity

# Counts that only grow (or nearly) are totals; the others are measurements, which keep long-term statistics too.
STATE_CLASSES = {
    STAT_FOLLOWERS: SensorStateClass.MEASUREMENT,
    STAT_FOLLOWING: SensorStateClass.MEASUREMENT,
    STAT_POSTS: SensorStateClass.MEASUREMENT,
    STAT_LIKES: SensorStateClass.MEASUREMENT,
    STAT_VIEWS: SensorStateClass.TOTAL_INCREASING,
}


async def async_setup_entry(
    hass: HomeAssistant, entry: SocialConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(SocialStatSensor(coordinator, key) for key in PLATFORM_STATS[coordinator.platform])


class SocialStatSensor(SocialEntity, SensorEntity):
    """One count of the account. The followers sensor carries the account and its other counts for the cards."""

    _attr_suggested_display_precision = 0
    # The other counts change at nearly every update, the followers rarely: recorded with the state, they would write
    # a row at each update and bloat the history the cards read. They have sensors of their own, which are recorded.
    _unrecorded_attributes = frozenset({STAT_FOLLOWING, STAT_POSTS, STAT_VIEWS, STAT_LIKES, "stale", "last_error"})

    def __init__(self, coordinator: SocialCoordinator, key: str) -> None:
        # YouTube calls them subscribers.
        translation_key = "subscribers" if key == STAT_FOLLOWERS and coordinator.platform == PLATFORM_YOUTUBE else key
        super().__init__(coordinator, key, translation_key)
        self._key = key
        self._attr_state_class = STATE_CLASSES[key]

    @property
    def native_value(self) -> int | None:
        return (self.coordinator.data or {}).get(self._key)

    @property
    def entity_picture(self) -> str | None:
        if self._key != STAT_FOLLOWERS:
            return None
        return (self.coordinator.data or {}).get("avatar")

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self._key != STAT_FOLLOWERS:
            return None
        data = self.coordinator.data or {}
        return {
            # How the cards find the accounts of this integration.
            "social_platform": self.coordinator.platform,
            "config_entry_id": self.coordinator.config_entry.entry_id,
            "username": data.get("username"),
            "display_name": data.get("name"),
            "url": data.get("url"),
            # The other counts, for the cards' second figure (views, likes or posts).
            **{key: data.get(key) for key in (STAT_FOLLOWING, STAT_POSTS, STAT_VIEWS, STAT_LIKES)},
            # True while the last update failed and the counts are the ones of the update before.
            "stale": self.coordinator.last_error is not None,
            "last_error": str(self.coordinator.last_error) if self.coordinator.last_error else None,
        }
