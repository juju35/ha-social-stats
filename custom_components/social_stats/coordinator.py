"""Data update coordinator for Social Stats: one account per config entry."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ACCESS_TOKEN, CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    InstagramApi,
    SocialAuthError,
    SocialError,
    SocialRateLimitError,
    TikTokApi,
    YouTubeApi,
)
from .const import (
    CONF_CHANNEL_ID,
    CONF_CLIENT_KEY,
    CONF_CLIENT_SECRET,
    CONF_INSTAGRAM_ID,
    CONF_PLATFORM,
    CONF_REFRESH_EXPIRES_AT,
    CONF_REFRESH_TOKEN,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN_EXPIRES_AT,
    CONF_TOKEN_REFRESHED_AT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    INSTAGRAM_REFRESH_EVERY,
    MIN_SCAN_INTERVAL,
    PLATFORM_INSTAGRAM,
    PLATFORM_YOUTUBE,
    TIKTOK_ACCESS_MARGIN,
)

_LOGGER = logging.getLogger(__name__)

type SocialConfigEntry = ConfigEntry[SocialCoordinator]


class SocialCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll one account of YouTube, Instagram or TikTok."""

    config_entry: SocialConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SocialConfigEntry) -> None:
        minutes = max(MIN_SCAN_INTERVAL, int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)))
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=timedelta(minutes=minutes))
        self.platform: str = entry.data[CONF_PLATFORM]
        session = async_get_clientsession(hass)
        data = entry.data
        self.youtube: YouTubeApi | None = None
        self.instagram: InstagramApi | None = None
        self.tiktok: TikTokApi | None = None
        if self.platform == PLATFORM_YOUTUBE:
            self.youtube = YouTubeApi(session, data[CONF_API_KEY])
        elif self.platform == PLATFORM_INSTAGRAM:
            self.instagram = InstagramApi(session, data[CONF_ACCESS_TOKEN], data.get(CONF_INSTAGRAM_ID))
        else:
            self.tiktok = TikTokApi(session, data[CONF_CLIENT_KEY], data[CONF_CLIENT_SECRET], data[CONF_REFRESH_TOKEN])
        self._access_expires: datetime | None = None
        # Set while the platform fails (quota, timeout, server error) and the last counts are kept: the sensors show
        # it in their `stale` / `last_error` attributes and the refresh service reports it.
        self.last_error: SocialError | None = None
        # When social_stats.refresh last fetched (throttled by MIN_MANUAL_REFRESH).
        self.last_manual_refresh: datetime | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            account = await self._fetch()
        except SocialAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SocialError as err:
            if self.data is None:
                if isinstance(err, SocialRateLimitError):
                    raise UpdateFailed(f"Rate limit reached, will retry later: {err}") from err
                raise UpdateFailed(str(err)) from err
            # A transient failure only delays the next update: keep the last counts instead of going unavailable,
            # which would break the history the card draws its curves from.
            _LOGGER.warning("%s update failed, keeping the last counts until the next update: %s", self.platform, err)
            self.last_error = err
            return self.data
        self.last_error = None
        return account

    async def _fetch(self) -> dict[str, Any]:
        if self.youtube is not None:
            return await self.youtube.get_channel(self.config_entry.data[CONF_CHANNEL_ID])
        if self.instagram is not None:
            await self._maybe_refresh_instagram()
            return await self.instagram.get_account()
        assert self.tiktok is not None
        return await self._fetch_tiktok()

    async def _maybe_refresh_instagram(self) -> None:
        """Refresh the long-lived token once a day, so that it never comes close to its 60 days."""
        assert self.instagram is not None
        if self.instagram.facebook:
            # Facebook Login tokens are not refreshed this way: a system user's token does not end.
            return
        data = self.config_entry.data
        now = dt_util.utcnow()
        refreshed = _parse(data.get(CONF_TOKEN_REFRESHED_AT))
        if refreshed is not None and now - refreshed < INSTAGRAM_REFRESH_EVERY:
            return
        try:
            token, expires_in = await self.instagram.refresh_token()
        except SocialAuthError:
            # A token younger than 24 hours cannot be refreshed yet: try with it as it is. A revoked one fails the
            # account call right after, which asks for a new token.
            _LOGGER.debug("Instagram token not refreshed (too recent, or revoked)")
            self._save({CONF_TOKEN_REFRESHED_AT: (now - INSTAGRAM_REFRESH_EVERY + timedelta(hours=1)).isoformat()})
            return
        except SocialError as err:
            _LOGGER.warning("Could not refresh the Instagram token, trying again at the next update: %s", err)
            return
        self._save(
            {
                CONF_ACCESS_TOKEN: token,
                CONF_TOKEN_REFRESHED_AT: now.isoformat(),
                CONF_TOKEN_EXPIRES_AT: (now + timedelta(seconds=expires_in)).isoformat() if expires_in else None,
            }
        )

    async def _fetch_tiktok(self) -> dict[str, Any]:
        assert self.tiktok is not None
        now = dt_util.utcnow()
        if self.tiktok.access_token is None or self._access_expires is None or now >= self._access_expires:
            await self._renew_tiktok()
        try:
            return await self.tiktok.get_account()
        except SocialAuthError:
            # The access token may have ended early: renew it once. A rejected refresh token raises from here.
            await self._renew_tiktok()
            return await self.tiktok.get_account()

    async def _renew_tiktok(self) -> None:
        assert self.tiktok is not None
        previous = self.tiktok.refresh_token
        answer = await self.tiktok.renew()
        now = dt_util.utcnow()
        self._access_expires = now + timedelta(seconds=int(answer.get("expires_in") or 86400)) - TIKTOK_ACCESS_MARGIN
        if self.tiktok.refresh_token != previous or answer.get("refresh_expires_in"):
            # TikTok may rotate the refresh token: the new one must survive a restart.
            refresh_expires = answer.get("refresh_expires_in")
            self._save(
                {
                    CONF_REFRESH_TOKEN: self.tiktok.refresh_token,
                    CONF_REFRESH_EXPIRES_AT: (now + timedelta(seconds=int(refresh_expires))).isoformat()
                    if refresh_expires
                    else self.config_entry.data.get(CONF_REFRESH_EXPIRES_AT),
                }
            )

    def _save(self, values: dict[str, Any]) -> None:
        """Store renewed tokens in the entry. Only an options change reloads the entry (see __init__)."""
        data = {**self.config_entry.data, **values}
        if data != dict(self.config_entry.data):
            self.hass.config_entries.async_update_entry(self.config_entry, data=data)


def _parse(value: Any) -> datetime | None:
    if not value:
        return None
    return dt_util.parse_datetime(str(value))
