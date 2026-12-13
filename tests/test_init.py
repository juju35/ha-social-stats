"""Tests of the setup, the sensors, the token renewals, the refresh service and the diagnostics."""

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_ACCESS_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.social_stats.api import (
    FACEBOOK_GRAPH,
    FACEBOOK_PAGES,
    INSTAGRAM_ME,
    INSTAGRAM_REFRESH,
    TIKTOK_TOKEN,
    TIKTOK_USER,
    YOUTUBE_CHANNELS,
    InstagramApi,
    SocialNotFoundError,
    parse_channel,
)
from custom_components.social_stats.const import (
    CONF_REFRESH_TOKEN,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN_EXPIRES_AT,
    CONF_TOKEN_REFRESHED_AT,
    DOMAIN,
)
from custom_components.social_stats.diagnostics import async_get_config_entry_diagnostics

from .common import (
    CHANNEL_ID,
    FACEBOOK_DATA,
    FACEBOOK_IG,
    FACEBOOK_PAGES_TWO,
    INSTAGRAM_BAD_TOKEN,
    INSTAGRAM_DATA,
    INSTAGRAM_OK,
    INSTAGRAM_REFRESHED,
    TIKTOK_DATA,
    TIKTOK_TOKEN_OK,
    TIKTOK_USER_OK,
    YOUTUBE_BAD_KEY,
    YOUTUBE_DATA,
    YOUTUBE_OK,
)


def _entry(hass: HomeAssistant, data: dict, unique_id: str, title: str = "Account", options=None) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data=data, unique_id=unique_id, title=title, options=options or {})
    entry.add_to_hass(hass)
    return entry


async def _setup(hass, entry):
    assert await async_setup_component(hass, "http", {})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.fixture
def youtube(hass, aioclient_mock):
    aioclient_mock.get(YOUTUBE_CHANNELS, json=YOUTUBE_OK)
    return _entry(hass, YOUTUBE_DATA, f"youtube_{CHANNEL_ID}", "YouTube · Maker Lab")


async def test_youtube_sensors(hass, youtube, stub_frontend):
    await _setup(hass, youtube)
    assert youtube.state is ConfigEntryState.LOADED
    subs = hass.states.get("sensor.youtube_maker_lab_subscribers")
    assert subs.state == "12340"
    assert subs.attributes["state_class"] == "measurement"
    assert subs.attributes["social_platform"] == "youtube"
    assert subs.attributes["config_entry_id"] == youtube.entry_id
    assert subs.attributes["username"] == "@makerlab"
    assert subs.attributes["url"] == "https://www.youtube.com/@makerlab"
    assert subs.attributes["views"] == 1482300
    assert subs.attributes["posts"] == 214
    assert subs.attributes["stale"] is False
    assert subs.attributes["entity_picture"] == "https://yt3.example/avatar.jpg"
    views = hass.states.get("sensor.youtube_maker_lab_views")
    assert views.state == "1482300"
    assert views.attributes["state_class"] == "total_increasing"
    assert hass.states.get("sensor.youtube_maker_lab_posts").state == "214"
    # The cards are served with the integration and added to the dashboard resources.
    lovelace = hass.data["lovelace"]
    resources = lovelace["resources"] if isinstance(lovelace, dict) else lovelace.resources
    urls = [item["url"] for item in resources.async_items()]
    assert len(urls) == 1
    assert urls[0].startswith("/social_stats_static/social-card.js?v=")
    stub_frontend.assert_not_called()


async def test_volatile_counts_stay_out_of_the_recorder(hass, youtube):
    await _setup(hass, youtube)
    entity = hass.data["entity_components"]["sensor"].get_entity("sensor.youtube_maker_lab_subscribers")
    # Shown on the state (the cards read them), but not written with each state row.
    assert {"views", "posts", "likes", "following", "stale", "last_error"} <= entity._unrecorded_attributes
    assert "social_platform" not in entity._unrecorded_attributes
    assert hass.states.get("sensor.youtube_maker_lab_subscribers").attributes["views"] == 1482300


async def test_hidden_subscriber_count(hass, aioclient_mock):
    hidden = {
        "items": [
            {
                **YOUTUBE_OK["items"][0],
                "statistics": {"hiddenSubscriberCount": True, "viewCount": "5", "videoCount": "1"},
            }
        ]
    }
    aioclient_mock.get(YOUTUBE_CHANNELS, json=hidden)
    entry = _entry(hass, YOUTUBE_DATA, f"youtube_{CHANNEL_ID}", "YouTube · Maker Lab")
    await _setup(hass, entry)
    assert hass.states.get("sensor.youtube_maker_lab_subscribers").state == "unknown"
    assert hass.states.get("sensor.youtube_maker_lab_views").state == "5"


async def test_a_transient_failure_keeps_the_counts(hass, aioclient_mock, youtube):
    await _setup(hass, youtube)
    aioclient_mock.clear_requests()
    aioclient_mock.get(YOUTUBE_CHANNELS, exc=TimeoutError())
    coordinator = youtube.runtime_data
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    subs = hass.states.get("sensor.youtube_maker_lab_subscribers")
    assert subs.state == "12340"
    assert subs.attributes["stale"] is True
    assert subs.attributes["last_error"] == "Timeout"


async def test_a_first_failure_retries_the_setup(hass, aioclient_mock):
    aioclient_mock.get(YOUTUBE_CHANNELS, exc=TimeoutError())
    entry = _entry(hass, YOUTUBE_DATA, f"youtube_{CHANNEL_ID}")
    assert await async_setup_component(hass, "http", {})
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_a_rejected_key_asks_for_a_new_one(hass, aioclient_mock):
    aioclient_mock.get(YOUTUBE_CHANNELS, json=YOUTUBE_BAD_KEY, status=400)
    entry = _entry(hass, YOUTUBE_DATA, f"youtube_{CHANNEL_ID}")
    assert await async_setup_component(hass, "http", {})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_instagram_token_refreshed_and_saved_without_reload(hass, aioclient_mock):
    aioclient_mock.get(INSTAGRAM_REFRESH, json=INSTAGRAM_REFRESHED)
    aioclient_mock.get(INSTAGRAM_ME, json=INSTAGRAM_OK)
    entry = _entry(hass, INSTAGRAM_DATA, "instagram_17841400000000000", "Instagram · Maker Lab")
    await _setup(hass, entry)
    assert entry.data[CONF_ACCESS_TOKEN] == "ig-token-2"
    assert entry.data[CONF_TOKEN_REFRESHED_AT]
    assert entry.data[CONF_TOKEN_EXPIRES_AT]
    coordinator = entry.runtime_data
    assert coordinator.instagram.token == "ig-token-2"
    # Saving the token did not reload the entry (same coordinator), and the account call used the new token.
    await hass.async_block_till_done()
    assert entry.runtime_data is coordinator
    _, url, _, _ = aioclient_mock.mock_calls[-1]
    assert url.query["access_token"] == "ig-token-2"
    state = hass.states.get("sensor.instagram_maker_lab_followers")
    assert state.state == "20610"
    assert hass.states.get("sensor.instagram_maker_lab_following").state == "312"
    # Refreshed once a day only.
    calls = aioclient_mock.call_count
    await coordinator.async_refresh()
    assert aioclient_mock.call_count == calls + 1


async def test_instagram_young_token_is_used_as_it_is(hass, aioclient_mock):
    aioclient_mock.get(INSTAGRAM_REFRESH, json=INSTAGRAM_BAD_TOKEN, status=400)
    aioclient_mock.get(INSTAGRAM_ME, json=INSTAGRAM_OK)
    entry = _entry(hass, INSTAGRAM_DATA, "instagram_17841400000000000", "Instagram · Maker Lab")
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data[CONF_ACCESS_TOKEN] == "ig-token"
    # Tried again in an hour, not at every update.
    refreshed = dt_util.parse_datetime(entry.data[CONF_TOKEN_REFRESHED_AT])
    assert dt_util.utcnow() - refreshed > timedelta(hours=22)


async def test_instagram_facebook_login_reads_the_account_without_refresh(hass, aioclient_mock):
    aioclient_mock.get(f"{FACEBOOK_GRAPH}/17841400000000000", json=FACEBOOK_IG)
    entry = _entry(hass, FACEBOOK_DATA, "instagram_17841400000000000", "Instagram · Maker Lab")
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.instagram_maker_lab_followers").state == "20610"
    assert hass.states.get("sensor.instagram_maker_lab_posts").state == "486"
    # No Instagram Login refresh for a Facebook Login token, and the token stays out of the URL.
    assert all(str(c[1]) != INSTAGRAM_REFRESH for c in aioclient_mock.mock_calls)
    _, url, _, headers = aioclient_mock.mock_calls[0]
    assert "access_token" not in url.query
    assert headers["Authorization"] == "Bearer EAAsystem"
    assert CONF_TOKEN_REFRESHED_AT not in entry.data


async def test_instagram_facebook_login_lost_permission_asks_for_new_credentials(hass, aioclient_mock):
    lost = {
        "error": {"message": "Object does not exist", "type": "GraphMethodException", "code": 100, "error_subcode": 33}
    }
    aioclient_mock.get(f"{FACEBOOK_GRAPH}/17841400000000000", json=lost, status=400)
    entry = _entry(hass, FACEBOOK_DATA, "instagram_17841400000000000", "Instagram · Maker Lab")
    assert await async_setup_component(hass, "http", {})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert [f["context"]["source"] for f in hass.config_entries.flow.async_progress()] == ["reauth"]


async def test_instagram_facebook_login_reads_every_page_of_pages(hass, aioclient_mock):

    first, second = FACEBOOK_PAGES_TWO["data"]
    aioclient_mock.get(
        FACEBOOK_PAGES,
        params={"after": "c1"},
        json={"data": [second]},
    )
    aioclient_mock.get(
        FACEBOOK_PAGES,
        json={"data": [first], "paging": {"cursors": {"after": "c1"}, "next": "https://graph.facebook.com/next"}},
    )
    accounts = await InstagramApi(async_get_clientsession(hass), "EAAsystem").linked_accounts()
    assert [a["username"] for a in accounts] == ["@maker.lab", "@maker.shop"]
    # The cursor, never the `next` URL, and never the token in the URL.
    assert all("access_token" not in c[1].query for c in aioclient_mock.mock_calls)


async def test_tiktok_rotated_refresh_token_is_saved(hass, aioclient_mock):
    aioclient_mock.post(TIKTOK_TOKEN, json=TIKTOK_TOKEN_OK)
    aioclient_mock.get(TIKTOK_USER, json=TIKTOK_USER_OK)
    entry = _entry(hass, TIKTOK_DATA, "tiktok_open-123", "TikTok · Maker Lab")
    await _setup(hass, entry)
    assert entry.data[CONF_REFRESH_TOKEN] == "rft.rotated"
    assert hass.states.get("sensor.tiktok_maker_lab_likes").state == "1120000"
    assert hass.states.get("sensor.tiktok_maker_lab_followers").attributes["likes"] == 1120000
    # The form sends the client secret and the refresh token, never in the URL.
    _, url, data, _ = aioclient_mock.mock_calls[0]
    assert "client_secret" not in str(url)
    assert data["refresh_token"] == "rft.1"
    # The access token is reused until it ends.
    tokens = sum(1 for c in aioclient_mock.mock_calls if str(c[1]) == TIKTOK_TOKEN)
    await entry.runtime_data.async_refresh()
    assert sum(1 for c in aioclient_mock.mock_calls if str(c[1]) == TIKTOK_TOKEN) == tokens


async def test_tiktok_expired_access_token_is_renewed_once(hass, aioclient_mock):
    aioclient_mock.post(TIKTOK_TOKEN, json=TIKTOK_TOKEN_OK)
    aioclient_mock.get(TIKTOK_USER, json=TIKTOK_USER_OK)
    entry = _entry(hass, TIKTOK_DATA, "tiktok_open-123", "TikTok · Maker Lab")
    await _setup(hass, entry)
    aioclient_mock.clear_requests()
    aioclient_mock.post(TIKTOK_TOKEN, json=TIKTOK_TOKEN_OK)
    aioclient_mock.get(TIKTOK_USER, json={"error": {"code": "access_token_invalid", "message": "expired"}}, status=401)
    await entry.runtime_data.async_refresh()
    # Renewed, retried once, then the reauth: the access token keeps failing.
    assert sum(1 for c in aioclient_mock.mock_calls if str(c[1]) == TIKTOK_TOKEN) == 1
    await hass.async_block_till_done()
    assert [f["context"]["source"] for f in hass.config_entries.flow.async_progress()] == ["reauth"]


async def test_refresh_service(hass, aioclient_mock, youtube):
    await _setup(hass, youtube)
    calls = aioclient_mock.call_count
    await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
    assert aioclient_mock.call_count == calls + 1
    # Throttled: a second call within 2 minutes reuses the counts.
    await hass.services.async_call(DOMAIN, "refresh", {"config_entry_id": youtube.entry_id}, blocking=True)
    assert aioclient_mock.call_count == calls + 1


async def test_refresh_service_reports_a_failure(hass, aioclient_mock, youtube):
    await _setup(hass, youtube)
    aioclient_mock.clear_requests()
    aioclient_mock.get(YOUTUBE_CHANNELS, exc=TimeoutError())
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
    assert err.value.translation_key == "refresh_failed"


async def test_refresh_service_without_account(hass, youtube):
    await _setup(hass, youtube)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "refresh", {"config_entry_id": "nope"}, blocking=True)


async def test_options_reload_the_entry(hass, youtube):
    await _setup(hass, youtube)
    coordinator = youtube.runtime_data
    hass.config_entries.async_update_entry(youtube, options={CONF_SCAN_INTERVAL: 60})
    await hass.async_block_till_done()
    assert youtube.runtime_data is not coordinator
    assert youtube.runtime_data.update_interval == timedelta(minutes=60)


async def test_polling(hass, aioclient_mock, youtube):
    await _setup(hass, youtube)
    calls = aioclient_mock.call_count
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=31))
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == calls + 1


async def test_diagnostics_hide_the_secrets(hass, aioclient_mock):
    aioclient_mock.post(TIKTOK_TOKEN, json=TIKTOK_TOKEN_OK)
    aioclient_mock.get(TIKTOK_USER, json=TIKTOK_USER_OK)
    entry = _entry(hass, TIKTOK_DATA, "tiktok_open-123", "TikTok · Maker Lab")
    await _setup(hass, entry)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    text = str(diag)
    for secret in ("rft.rotated", "act.1", "avatar.jpg"):
        assert secret not in text, secret
    for key in ("client_key", "client_secret", "refresh_token"):
        assert diag["entry"]["data"][key] == "**REDACTED**", key
    assert diag["coordinator"]["account"]["followers"] == 25480


async def test_unload(hass, youtube):
    await _setup(hass, youtube)
    assert await hass.config_entries.async_unload(youtube.entry_id)
    assert youtube.state is ConfigEntryState.NOT_LOADED


@pytest.mark.parametrize(
    ("text", "param"),
    [
        (CHANNEL_ID, {"id": CHANNEL_ID}),
        (f"https://www.youtube.com/channel/{CHANNEL_ID}", {"id": CHANNEL_ID}),
        ("https://youtube.com/@Maker.Lab", {"forHandle": "@Maker.Lab"}),
        ("@makerlab", {"forHandle": "@makerlab"}),
        (" makerlab ", {"forHandle": "@makerlab"}),
        ("https://www.youtube.com/user/MakerLabTV", {"forUsername": "MakerLabTV"}),
        ("https://www.youtube.com/c/MakerLab/videos", {"forHandle": "@MakerLab"}),
    ],
)
def test_parse_channel(text, param):
    assert parse_channel(text) == param


def test_parse_channel_empty():
    with pytest.raises(SocialNotFoundError):
        parse_channel("  ")
