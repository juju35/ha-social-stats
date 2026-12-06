"""Config flow for Social Stats: one entry per account, of YouTube, Instagram or TikTok."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ACCESS_TOKEN, CONF_API_KEY
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util import dt as dt_util

from .api import (
    InstagramApi,
    SocialAuthError,
    SocialError,
    SocialNotFoundError,
    SocialRateLimitError,
    TikTokApi,
    YouTubeApi,
)
from .const import (
    CONF_CHANNEL,
    CONF_CHANNEL_ID,
    CONF_CLIENT_KEY,
    CONF_CLIENT_SECRET,
    CONF_PLATFORM,
    CONF_REFRESH_EXPIRES_AT,
    CONF_REFRESH_TOKEN,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    PLATFORM_INSTAGRAM,
    PLATFORM_NAMES,
    PLATFORM_TIKTOK,
    PLATFORM_YOUTUBE,
)

SECRET = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
TEXT = TextSelector()

YOUTUBE_SCHEMA = vol.Schema({vol.Required(CONF_API_KEY): SECRET, vol.Required(CONF_CHANNEL): TEXT})
YOUTUBE_REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_API_KEY): SECRET})
INSTAGRAM_SCHEMA = vol.Schema({vol.Required(CONF_ACCESS_TOKEN): SECRET})
TIKTOK_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_CLIENT_KEY): TEXT,
        vol.Required(CONF_CLIENT_SECRET): SECRET,
        vol.Required(CONF_REFRESH_TOKEN): SECRET,
    }
)


def _unique_id(platform: str, account_id: str) -> str:
    return f"{platform}_{account_id}"


def _title(account: dict[str, Any]) -> str:
    name = account.get("name") or account.get("username") or account.get("account_id")
    return f"{PLATFORM_NAMES[account['platform']]} · {name}"


def _error(err: SocialError) -> str:
    if isinstance(err, SocialNotFoundError):
        return "channel_not_found"
    if isinstance(err, SocialAuthError):
        return "invalid_auth"
    if isinstance(err, SocialRateLimitError):
        return "rate_limited"
    return "cannot_connect"


def _strip(user_input: dict[str, Any]) -> dict[str, Any]:
    return {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items()}


class SocialStatsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add an account: pick its platform, then give its key or tokens."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="user", menu_options=[PLATFORM_YOUTUBE, PLATFORM_INSTAGRAM, PLATFORM_TIKTOK]
        )

    async def _check(self, platform: str, values: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        """The account and the entry data for these values; raises SocialError."""
        session = async_get_clientsession(self.hass)
        if platform == PLATFORM_YOUTUBE:
            channel = values.get(CONF_CHANNEL) or values[CONF_CHANNEL_ID]
            account = await YouTubeApi(session, values[CONF_API_KEY]).get_channel(channel)
            return account, {
                CONF_PLATFORM: platform,
                CONF_API_KEY: values[CONF_API_KEY],
                CONF_CHANNEL_ID: account["account_id"],
            }
        if platform == PLATFORM_INSTAGRAM:
            account = await InstagramApi(session, values[CONF_ACCESS_TOKEN]).get_account()
            # Not refreshed yet: the coordinator refreshes it at its first update (once the token is 24 hours old).
            return account, {CONF_PLATFORM: platform, CONF_ACCESS_TOKEN: values[CONF_ACCESS_TOKEN]}
        api = TikTokApi(session, values[CONF_CLIENT_KEY], values[CONF_CLIENT_SECRET], values[CONF_REFRESH_TOKEN])
        answer = await api.renew()
        account = await api.get_account()
        refresh_expires = answer.get("refresh_expires_in")
        return account, {
            CONF_PLATFORM: platform,
            CONF_CLIENT_KEY: values[CONF_CLIENT_KEY],
            CONF_CLIENT_SECRET: values[CONF_CLIENT_SECRET],
            # TikTok may have sent a new refresh token with the access token: keep that one.
            CONF_REFRESH_TOKEN: api.refresh_token,
            CONF_REFRESH_EXPIRES_AT: (dt_util.utcnow() + timedelta(seconds=int(refresh_expires))).isoformat()
            if refresh_expires
            else None,
        }

    async def _step_platform(
        self, platform: str, schema: vol.Schema, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            values = _strip(user_input)
            try:
                account, data = await self._check(platform, values)
            except SocialError as err:
                errors["base"] = _error(err)
            else:
                await self.async_set_unique_id(_unique_id(platform, account["account_id"]))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=_title(account), data=data)
        return self.async_show_form(
            step_id=platform,
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    async def async_step_youtube(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._step_platform(PLATFORM_YOUTUBE, YOUTUBE_SCHEMA, user_input)

    async def async_step_instagram(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._step_platform(PLATFORM_INSTAGRAM, INSTAGRAM_SCHEMA, user_input)

    async def async_step_tiktok(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._step_platform(PLATFORM_TIKTOK, TIKTOK_SCHEMA, user_input)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """A new key or new tokens for the same account."""
        entry = self._get_reauth_entry()
        platform = entry.data[CONF_PLATFORM]
        schema = {
            PLATFORM_YOUTUBE: YOUTUBE_REAUTH_SCHEMA,
            PLATFORM_INSTAGRAM: INSTAGRAM_SCHEMA,
            PLATFORM_TIKTOK: TIKTOK_SCHEMA,
        }[platform]
        errors: dict[str, str] = {}
        if user_input is not None:
            values = {**entry.data, **_strip(user_input)}
            try:
                account, data = await self._check(platform, values)
            except SocialError as err:
                errors["base"] = _error(err)
            else:
                if _unique_id(platform, account["account_id"]) != entry.unique_id:
                    return self.async_abort(reason="wrong_account")
                return self.async_update_reload_and_abort(entry, data=data)
        suggested = {CONF_CLIENT_KEY: entry.data.get(CONF_CLIENT_KEY)} if platform == PLATFORM_TIKTOK else {}
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
            description_placeholders={"account": entry.title},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SocialStatsOptionsFlow()


class SocialStatsOptionsFlow(OptionsFlow):
    """How often the account is polled."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])})
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=MAX_SCAN_INTERVAL,
                        step=1,
                        unit_of_measurement="min",
                        mode=NumberSelectorMode.BOX,
                    )
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
