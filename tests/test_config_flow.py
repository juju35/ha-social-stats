"""Tests of the config, reauth and options flows."""

from homeassistant import config_entries
from homeassistant.const import CONF_ACCESS_TOKEN, CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.social_stats.api import (
    FACEBOOK_GRAPH,
    FACEBOOK_PAGES,
    INSTAGRAM_ME,
    TIKTOK_TOKEN,
    TIKTOK_USER,
    YOUTUBE_CHANNELS,
)
from custom_components.social_stats.const import (
    CONF_CHANNEL,
    CONF_CHANNEL_ID,
    CONF_CLIENT_KEY,
    CONF_CLIENT_SECRET,
    CONF_PLATFORM,
    CONF_REFRESH_TOKEN,
    CONF_SCAN_INTERVAL,
    DOMAIN,
)

from .common import (
    CHANNEL_ID,
    FACEBOOK_IG,
    FACEBOOK_PAGES_ONE,
    FACEBOOK_PAGES_TWO,
    INSTAGRAM_BAD_TOKEN,
    INSTAGRAM_OK,
    TIKTOK_TOKEN_OK,
    TIKTOK_USER_OK,
    YOUTUBE_BAD_KEY,
    YOUTUBE_DATA,
    YOUTUBE_OK,
    YOUTUBE_QUOTA,
)


async def _start(hass: HomeAssistant, platform: str):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["youtube", "instagram", "tiktok"]
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": platform})


async def _unload_after_reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Let the reload scheduled by a successful reauth/reconfigure finish, then unload the entry.

    Otherwise the coordinator it sets up can leave its refresh timer behind (lingering timer at teardown).
    """
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_youtube(hass, aioclient_mock):
    aioclient_mock.get(YOUTUBE_CHANNELS, json=YOUTUBE_OK)
    result = await _start(hass, "youtube")
    assert result["step_id"] == "youtube"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: " yt-key ", CONF_CHANNEL: "https://www.youtube.com/@makerlab"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "YouTube · Maker Lab"
    assert result["data"] == {CONF_PLATFORM: "youtube", CONF_API_KEY: "yt-key", CONF_CHANNEL_ID: CHANNEL_ID}
    assert result["result"].unique_id == f"youtube_{CHANNEL_ID}"
    # The handle of the URL is what YouTube is asked for.
    _, url, _, _ = aioclient_mock.mock_calls[0]
    assert url.query["forHandle"] == "@makerlab"
    assert url.query["key"] == "yt-key"


async def test_youtube_errors(hass, aioclient_mock):
    result = await _start(hass, "youtube")
    for answer, status, error in (
        (YOUTUBE_BAD_KEY, 400, "invalid_auth"),
        (YOUTUBE_QUOTA, 403, "rate_limited"),
        ({"items": []}, 200, "channel_not_found"),
    ):
        aioclient_mock.clear_requests()
        aioclient_mock.get(YOUTUBE_CHANNELS, json=answer, status=status)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_API_KEY: "k", CONF_CHANNEL: "makerlab"}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": error}


async def test_youtube_cannot_connect(hass, aioclient_mock):
    aioclient_mock.get(YOUTUBE_CHANNELS, exc=TimeoutError())
    result = await _start(hass, "youtube")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "k", CONF_CHANNEL: "x"})
    assert result["errors"] == {"base": "cannot_connect"}


async def test_already_configured(hass, aioclient_mock):
    MockConfigEntry(domain=DOMAIN, data=YOUTUBE_DATA, unique_id=f"youtube_{CHANNEL_ID}").add_to_hass(hass)
    aioclient_mock.get(YOUTUBE_CHANNELS, json=YOUTUBE_OK)
    result = await _start(hass, "youtube")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "k", CONF_CHANNEL: CHANNEL_ID}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_instagram(hass, aioclient_mock):
    aioclient_mock.get(INSTAGRAM_ME, json=INSTAGRAM_OK)
    result = await _start(hass, "instagram")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "ig-token"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Instagram · Maker Lab"
    assert result["data"] == {CONF_PLATFORM: "instagram", CONF_ACCESS_TOKEN: "ig-token"}
    assert result["result"].unique_id == "instagram_17841400000000000"


async def test_instagram_bad_token(hass, aioclient_mock):
    aioclient_mock.get(INSTAGRAM_ME, json=INSTAGRAM_BAD_TOKEN, status=400)
    result = await _start(hass, "instagram")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "bad"})
    assert result["errors"] == {"base": "invalid_auth"}


async def test_instagram_facebook_login(hass, aioclient_mock):
    aioclient_mock.get(FACEBOOK_PAGES, json=FACEBOOK_PAGES_ONE)
    result = await _start(hass, "instagram")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "EAAsystem"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Instagram · Maker Lab"
    assert result["data"] == {
        CONF_PLATFORM: "instagram",
        CONF_ACCESS_TOKEN: "EAAsystem",
        "instagram_id": "17841400000000000",
    }
    # Same unique id as with Instagram Login: the account's id.
    assert result["result"].unique_id == "instagram_17841400000000000"
    # The token goes in a header, not in the URL.
    _, url, _, headers = aioclient_mock.mock_calls[0]
    assert "access_token" not in url.query
    assert headers["Authorization"] == "Bearer EAAsystem"


async def test_instagram_facebook_login_picks_one_of_several(hass, aioclient_mock):
    aioclient_mock.get(FACEBOOK_PAGES, json=FACEBOOK_PAGES_TWO)
    account = FACEBOOK_PAGES_TWO["data"][1]["instagram_business_account"]
    aioclient_mock.get(f"{FACEBOOK_GRAPH}/{account['id']}", json=account)
    result = await _start(hass, "instagram")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "EAAsystem"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "instagram_account"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"instagram_id": "17841400000000001"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Instagram · Maker Shop"
    assert result["result"].unique_id == "instagram_17841400000000001"


async def test_instagram_facebook_login_without_account(hass, aioclient_mock):
    aioclient_mock.get(FACEBOOK_PAGES, json={"data": [{"id": "1002"}]})
    result = await _start(hass, "instagram")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "EAAsystem"})
    assert result["errors"] == {"base": "no_instagram_account"}


async def test_reauth_instagram_to_facebook_login(hass, aioclient_mock):
    account = FACEBOOK_PAGES_TWO["data"][1]["instagram_business_account"]
    aioclient_mock.get(f"{FACEBOOK_GRAPH}/{account['id']}", json=account)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_PLATFORM: "instagram", CONF_ACCESS_TOKEN: "IGold"},
        unique_id="instagram_17841400000000001",
        title="Instagram · Maker Shop",
    )
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "EAAsystem"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == {
        CONF_PLATFORM: "instagram",
        CONF_ACCESS_TOKEN: "EAAsystem",
        "instagram_id": "17841400000000001",
    }
    await _unload_after_reload(hass, entry)


async def test_instagram_facebook_login_skips_the_accounts_already_added(hass, aioclient_mock):
    aioclient_mock.get(FACEBOOK_PAGES, json=FACEBOOK_PAGES_TWO)
    MockConfigEntry(domain=DOMAIN, data={}, unique_id="instagram_17841400000000000").add_to_hass(hass)
    result = await _start(hass, "instagram")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "EAAsystem"})
    # The one left is taken directly, without the choice.
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "instagram_17841400000000001"


async def test_instagram_facebook_login_every_account_already_added(hass, aioclient_mock):
    aioclient_mock.get(FACEBOOK_PAGES, json=FACEBOOK_PAGES_ONE)
    MockConfigEntry(domain=DOMAIN, data={}, unique_id="instagram_17841400000000000").add_to_hass(hass)
    result = await _start(hass, "instagram")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "EAAsystem"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reconfigure_instagram_to_facebook_login(hass, aioclient_mock):
    account = FACEBOOK_PAGES_TWO["data"][0]["instagram_business_account"]
    aioclient_mock.get(f"{FACEBOOK_GRAPH}/{account['id']}", json=account)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_PLATFORM: "instagram", CONF_ACCESS_TOKEN: "IGworking"},
        unique_id="instagram_17841400000000000",
        title="Instagram · Maker Lab",
    )
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "EAAsystem"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {
        CONF_PLATFORM: "instagram",
        CONF_ACCESS_TOKEN: "EAAsystem",
        "instagram_id": "17841400000000000",
    }
    await _unload_after_reload(hass, entry)


async def test_reconfigure_with_another_account(hass, aioclient_mock):
    aioclient_mock.get(INSTAGRAM_ME, json=INSTAGRAM_OK)
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_PLATFORM: "instagram", CONF_ACCESS_TOKEN: "IGa"}, unique_id="instagram_999"
    )
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "IGb"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_account"


async def test_tiktok_keeps_the_rotated_refresh_token(hass, aioclient_mock):
    aioclient_mock.post(TIKTOK_TOKEN, json=TIKTOK_TOKEN_OK)
    aioclient_mock.get(TIKTOK_USER, json=TIKTOK_USER_OK)
    result = await _start(hass, "tiktok")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_CLIENT_KEY: "ck", CONF_CLIENT_SECRET: "cs", CONF_REFRESH_TOKEN: "rft.1"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "TikTok · Maker Lab"
    assert result["data"][CONF_REFRESH_TOKEN] == "rft.rotated"
    assert result["data"]["refresh_expires_at"]
    assert result["result"].unique_id == "tiktok_open-123"
    # The profile scope was granted: the username is asked too.
    _, url, _, headers = aioclient_mock.mock_calls[1]
    assert "username" in url.query["fields"]
    assert headers["Authorization"] == "Bearer act.1"


async def test_tiktok_without_the_stats_scope(hass, aioclient_mock):
    aioclient_mock.post(TIKTOK_TOKEN, json={**TIKTOK_TOKEN_OK, "scope": "user.info.basic"})
    result = await _start(hass, "tiktok")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_CLIENT_KEY: "ck", CONF_CLIENT_SECRET: "cs", CONF_REFRESH_TOKEN: "rft.1"}
    )
    assert result["errors"] == {"base": "invalid_auth"}


async def test_tiktok_rejected_refresh_token(hass, aioclient_mock):
    aioclient_mock.post(TIKTOK_TOKEN, json={"error": "invalid_grant", "error_description": "expired"}, status=400)
    result = await _start(hass, "tiktok")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_CLIENT_KEY: "ck", CONF_CLIENT_SECRET: "cs", CONF_REFRESH_TOKEN: "old"}
    )
    assert result["errors"] == {"base": "invalid_auth"}


async def test_reauth_youtube(hass, aioclient_mock):
    entry = MockConfigEntry(domain=DOMAIN, data=YOUTUBE_DATA, unique_id=f"youtube_{CHANNEL_ID}")
    entry.add_to_hass(hass)
    aioclient_mock.get(YOUTUBE_CHANNELS, json=YOUTUBE_OK)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    assert list(result["data_schema"].schema) == [CONF_API_KEY]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "new-key"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == "new-key"
    assert entry.data[CONF_CHANNEL_ID] == CHANNEL_ID
    await _unload_after_reload(hass, entry)


async def test_reauth_with_another_account(hass, aioclient_mock):
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_PLATFORM: "instagram", CONF_ACCESS_TOKEN: "old"}, unique_id="instagram_other"
    )
    entry.add_to_hass(hass)
    aioclient_mock.get(INSTAGRAM_ME, json=INSTAGRAM_OK)
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "someone-else"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_account"
    assert entry.data[CONF_ACCESS_TOKEN] == "old"


async def test_options(hass, aioclient_mock):
    entry = MockConfigEntry(domain=DOMAIN, data=YOUTUBE_DATA, unique_id=f"youtube_{CHANNEL_ID}")
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_SCAN_INTERVAL: 60.0})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_SCAN_INTERVAL: 60}


async def test_an_answer_without_account_id_is_refused(hass, aioclient_mock):
    aioclient_mock.get(INSTAGRAM_ME, json={**INSTAGRAM_OK, "user_id": None, "id": None})
    result = await _start(hass, "instagram")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ACCESS_TOKEN: "ig-token"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_unified_login_without_pages(hass, aioclient_mock):
    """Use the exact account id, including digits beyond JavaScript's safe integer range."""
    account_id = "17841400000000003"
    aioclient_mock.get(f"{FACEBOOK_GRAPH}/{account_id}", json={**FACEBOOK_IG, "id": account_id})
    result = await _start(hass, "instagram")
    values = {CONF_ACCESS_TOKEN: "EAAdirect", "instagram_id": f" {account_id} "}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], values)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == f"instagram_{account_id}"
    assert result["data"]["instagram_id"] == account_id
    assert aioclient_mock.mock_calls
    for method, url, _, headers in aioclient_mock.mock_calls:
        assert method == "GET"
        assert url.path.endswith(f"/{account_id}")
        assert "access_token" not in url.query
        assert headers["Authorization"] == "Bearer EAAdirect"
    result = await _start(hass, "instagram")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], values)
    assert result["reason"] == "already_configured"


async def test_unified_login_invalid_or_mismatched_id(hass, aioclient_mock):
    result = await _start(hass, "instagram")
    values = {CONF_ACCESS_TOKEN: "EAAdirect", "instagram_id": "me/accounts"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], values)
    assert result["errors"] == {"base": "no_instagram_account"}
    assert not aioclient_mock.mock_calls
    aioclient_mock.get(f"{FACEBOOK_GRAPH}/123", json=FACEBOOK_IG)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**values, "instagram_id": "123"})
    assert result["errors"] == {"base": "no_instagram_account"}


async def test_unified_login_empty_pages_then_enter_id(hass, aioclient_mock):
    aioclient_mock.get(FACEBOOK_PAGES, json={"data": []})
    aioclient_mock.get(f"{FACEBOOK_GRAPH}/{FACEBOOK_IG['id']}", json=FACEBOOK_IG)
    result = await _start(hass, "instagram")
    values = {CONF_ACCESS_TOKEN: "EAAdirect", "instagram_id": ""}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], values)
    assert result["errors"] == {"base": "no_instagram_account"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**values, "instagram_id": FACEBOOK_IG["id"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
