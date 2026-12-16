"""Config flow for Social Stats: one entry per account, of YouTube, Instagram or TikTok."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import SOURCE_USER, ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ACCESS_TOKEN, CONF_API_KEY
from homeassistant.core import callback
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util import dt as dt_util

from .api import (
    InstagramAccountNotFoundError,
    InstagramApi,
    SocialAuthError,
    SocialError,
    SocialNotFoundError,
    SocialRateLimitError,
    TikTokApi,
    YouTubeApi,
    is_facebook_token,
)
from .const import (
    CONF_CHANNEL,
    CONF_CHANNEL_ID,
    CONF_CLIENT_KEY,
    CONF_CLIENT_SECRET,
    CONF_INSTAGRAM_ID,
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
INSTAGRAM_REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_ACCESS_TOKEN): SECRET})
INSTAGRAM_SCHEMA = INSTAGRAM_REAUTH_SCHEMA.extend({vol.Optional(CONF_INSTAGRAM_ID): TEXT})
TIKTOK_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_CLIENT_KEY): TEXT,
        vol.Required(CONF_CLIENT_SECRET): SECRET,
        vol.Required(CONF_REFRESH_TOKEN): SECRET,
    }
)


class InstagramChoice(Exception):
    """A Facebook Login token reaches several Instagram accounts: the user picks one."""

    def __init__(self, accounts: list[dict[str, Any]]) -> None:
        super().__init__("Several Instagram accounts")
        self.accounts = accounts


def _unique_id(platform: str, account_id: str) -> str:
    return f"{platform}_{account_id}"


def _title(account: dict[str, Any]) -> str:
    name = account.get("name") or account.get("username") or account.get("account_id")
    return f"{PLATFORM_NAMES[account['platform']]} · {name}"


def _error(err: SocialError) -> str:
    if isinstance(err, InstagramAccountNotFoundError):
        return "no_instagram_account"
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

    # A Facebook Login token reaching several Instagram accounts: the values entered, and the accounts to pick from.
    _instagram_values: dict[str, Any]
    _instagram_accounts: list[dict[str, Any]]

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
            token = values[CONF_ACCESS_TOKEN]
            if is_facebook_token(token):
                # A system user can be assigned an Instagram account directly, without any Page.
                # A known id (also on reauth/reconfigure) uses the same endpoint as polling.
                wanted = values.get(CONF_INSTAGRAM_ID)
                if wanted:
                    if not wanted.isascii() or not wanted.isdecimal():
                        raise InstagramAccountNotFoundError("Expected a numeric Instagram account id")
                    account = await InstagramApi(session, token, wanted).get_account()
                    if account["account_id"] != wanted or not account["username"]:
                        raise InstagramAccountNotFoundError("Unexpected Instagram account")
                else:
                    accounts = await InstagramApi(session, token).linked_accounts()
                    if not accounts:
                        raise InstagramAccountNotFoundError("No Instagram account linked to this token")
                    if self.source == SOURCE_USER:
                        added = self._async_current_ids(include_ignore=False)
                        accounts = [a for a in accounts if _unique_id(platform, a["account_id"]) not in added]
                        if not accounts:
                            raise AbortFlow("already_configured")
                    if len(accounts) > 1:
                        raise InstagramChoice(accounts)
                    account = accounts[0]
                return account, {
                    CONF_PLATFORM: platform,
                    CONF_ACCESS_TOKEN: token,
                    CONF_INSTAGRAM_ID: account["account_id"],
                }
            account = await InstagramApi(session, token).get_account()
            # Not refreshed yet: the coordinator refreshes it at its first update (once the token is 24 hours old).
            return account, {CONF_PLATFORM: platform, CONF_ACCESS_TOKEN: token}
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
            except InstagramChoice as choice:
                self._instagram_values = values
                self._instagram_accounts = choice.accounts
                return await self.async_step_instagram_account()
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

    async def async_step_instagram_account(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The Instagram account to follow, among those the Facebook Login token reaches."""
        if user_input is not None:
            return await self._step_platform(
                PLATFORM_INSTAGRAM, INSTAGRAM_SCHEMA, {**self._instagram_values, **user_input}
            )
        options = [
            SelectOptionDict(value=a["account_id"], label=" · ".join(filter(None, (a["name"], a["username"]))))
            for a in self._instagram_accounts
        ]
        return self.async_show_form(
            step_id="instagram_account",
            data_schema=vol.Schema(
                {vol.Required(CONF_INSTAGRAM_ID): SelectSelector(SelectSelectorConfig(options=options))}
            ),
        )

    async def async_step_tiktok(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._step_platform(PLATFORM_TIKTOK, TIKTOK_SCHEMA, user_input)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """A new key or new tokens for the same account, once the platform rejected the old ones."""
        return await self._new_credentials(self._get_reauth_entry(), "reauth_confirm", user_input)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """A new key or new tokens for the same account at any time, e.g. from Instagram Login to Facebook Login."""
        return await self._new_credentials(self._get_reconfigure_entry(), "reconfigure", user_input)

    async def _new_credentials(
        self, entry: ConfigEntry, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        platform = entry.data[CONF_PLATFORM]
        schema = {
            PLATFORM_YOUTUBE: YOUTUBE_REAUTH_SCHEMA,
            PLATFORM_INSTAGRAM: INSTAGRAM_REAUTH_SCHEMA,
            PLATFORM_TIKTOK: TIKTOK_SCHEMA,
        }[platform]
        errors: dict[str, str] = {}
        if user_input is not None:
            values = {**entry.data, **_strip(user_input)}
            if platform == PLATFORM_INSTAGRAM:
                # Facebook Login reads the entry's account, named by its unique id, also when it had Instagram Login.
                values[CONF_INSTAGRAM_ID] = str(entry.unique_id).removeprefix(f"{PLATFORM_INSTAGRAM}_")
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
            step_id=step_id,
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
