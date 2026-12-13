"""Small async clients for the YouTube Data API, the Instagram API and the TikTok Display API.

Each client returns the account as one flat dict (see ``account``): the platform, who the account is, and its counts
(None when the platform does not give one, or hides it).
"""

from __future__ import annotations

import re
from typing import Any

import aiohttp

from .const import (
    PLATFORM_INSTAGRAM,
    PLATFORM_TIKTOK,
    PLATFORM_YOUTUBE,
    STAT_FOLLOWERS,
    STAT_FOLLOWING,
    STAT_LIKES,
    STAT_POSTS,
    STAT_VIEWS,
)

TIMEOUT = aiohttp.ClientTimeout(total=30)

YOUTUBE_CHANNELS = "https://www.googleapis.com/youtube/v3/channels"
INSTAGRAM_BASE = "https://graph.instagram.com"
INSTAGRAM_VERSION = "v23.0"
INSTAGRAM_ME = f"{INSTAGRAM_BASE}/{INSTAGRAM_VERSION}/me"
INSTAGRAM_REFRESH = f"{INSTAGRAM_BASE}/refresh_access_token"
INSTAGRAM_FIELDS = "user_id,username,name,profile_picture_url,followers_count,follows_count,media_count"
# Instagram API with Facebook Login (Meta's "Unified Login"): a Facebook user or system user token (EAA…) on the
# Facebook Graph API, which reaches the Instagram professional accounts linked to the Pages it manages.
FACEBOOK_GRAPH = f"https://graph.facebook.com/{INSTAGRAM_VERSION}"
FACEBOOK_IG_FIELDS = "id,username,name,profile_picture_url,followers_count,follows_count,media_count"
FACEBOOK_PAGES = f"{FACEBOOK_GRAPH}/me/accounts"
# Pages of 100 Facebook Pages read at most, when looking for the linked Instagram accounts.
FACEBOOK_MAX_PAGES = 20
TIKTOK_TOKEN = "https://open.tiktokapis.com/v2/oauth/token/"
TIKTOK_USER = "https://open.tiktokapis.com/v2/user/info/"
TIKTOK_FIELDS = "open_id,avatar_url,display_name,follower_count,following_count,likes_count,video_count"
# Asked only when the token was granted user.info.profile.
TIKTOK_PROFILE_FIELDS = "username,profile_deep_link"

CHANNEL_ID = re.compile(r"^UC[\w-]{22}$")
CHANNEL_IN_URL = re.compile(r"youtube\.com/channel/(UC[\w-]{22})", re.IGNORECASE)
HANDLE_IN_URL = re.compile(r"youtube\.com/(@[\w.\-·]+)", re.IGNORECASE)
# Older channel URLs: /user/NAME is a legacy username, /c/NAME a custom URL, which is nearly always the handle now.
USER_IN_URL = re.compile(r"youtube\.com/user/([\w.\-]+)", re.IGNORECASE)
CUSTOM_IN_URL = re.compile(r"youtube\.com/c/([\w.\-]+)", re.IGNORECASE)


class SocialError(Exception):
    """Generic error of a platform's API."""


class SocialAuthError(SocialError):
    """The key or token was rejected, or lacks a permission: the user must enter a new one."""


class SocialRateLimitError(SocialError):
    """The platform's quota or rate limit was reached."""


class SocialNotFoundError(SocialError):
    """The account (YouTube channel) does not exist."""


class InstagramAccountNotFoundError(SocialNotFoundError):
    """A Facebook Login token reaches no Instagram account (or not the one asked for)."""


def account(platform: str, account_id: Any, **values: Any) -> dict[str, Any]:
    """The flat dict every client returns. An answer without the account's id is refused: the id makes the entry's
    unique id, and a missing one would make every such account the same."""
    if account_id in (None, "", "None"):
        raise SocialError(f"{platform} sent no account id")
    data: dict[str, Any] = {
        "platform": platform,
        "account_id": str(account_id),
        "username": None,
        "name": None,
        "url": None,
        "avatar": None,
        STAT_FOLLOWERS: None,
        STAT_FOLLOWING: None,
        STAT_POSTS: None,
        STAT_VIEWS: None,
        STAT_LIKES: None,
    }
    data.update(values)
    return data


def _int(value: Any) -> int | None:
    """A count as an int: YouTube sends strings, a missing or hidden count stays None."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


async def _json(session: aiohttp.ClientSession, method: str, url: str, **kwargs: Any) -> tuple[int, Any]:
    """Status and decoded JSON body of a request, with every network failure as a SocialError."""
    try:
        async with session.request(method, url, timeout=TIMEOUT, **kwargs) as resp:
            try:
                data = await resp.json(content_type=None)
            except ValueError as err:
                raise SocialError(f"Invalid response (HTTP {resp.status})") from err
            return resp.status, data
    except TimeoutError as err:
        # aiohttp timeouts are TimeoutError, which isn't an aiohttp.ClientError.
        raise SocialError("Timeout") from err
    except aiohttp.ClientError as err:
        raise SocialError(f"Cannot connect: {err}") from err


def parse_channel(text: str) -> dict[str, str]:
    """The YouTube API parameter that finds a channel from what the user typed: its id, its handle or its URL."""
    value = text.strip()
    if match := CHANNEL_IN_URL.search(value):
        return {"id": match.group(1)}
    if match := HANDLE_IN_URL.search(value):
        return {"forHandle": match.group(1)}
    if match := USER_IN_URL.search(value):
        return {"forUsername": match.group(1)}
    if match := CUSTOM_IN_URL.search(value):
        return {"forHandle": f"@{match.group(1)}"}
    if CHANNEL_ID.match(value):
        return {"id": value}
    if value and not value.startswith("@"):
        value = f"@{value}"
    if len(value) < 2:
        raise SocialNotFoundError("No channel given")
    return {"forHandle": value}


class YouTubeApi:
    """YouTube Data API v3: the public statistics of a channel, with an API key (no OAuth)."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str) -> None:
        self._session = session
        self._api_key = api_key

    async def get_channel(self, channel: str) -> dict[str, Any]:
        """The channel given by its id, handle or URL. Costs one unit of the 10,000 daily quota units."""
        params = {"part": "snippet,statistics", "key": self._api_key, **parse_channel(channel)}
        status, data = await _json(self._session, "GET", YOUTUBE_CHANNELS, params=params)
        if not isinstance(data, dict):
            raise SocialError("Unexpected response from YouTube")
        if error := data.get("error"):
            reasons = {e.get("reason") for e in error.get("errors") or [] if isinstance(e, dict)}
            message = str(error.get("message") or f"HTTP {status}")
            if reasons & {"quotaExceeded", "rateLimitExceeded", "dailyLimitExceeded", "userRateLimitExceeded"}:
                raise SocialRateLimitError(message)
            if status in (400, 401, 403):
                raise SocialAuthError(message)
            raise SocialError(message)
        items = [i for i in data.get("items") or [] if isinstance(i, dict)]
        if not items:
            raise SocialNotFoundError(f"YouTube channel not found: {channel}")
        item = items[0]
        snippet = item.get("snippet") or {}
        stats = item.get("statistics") or {}
        handle = snippet.get("customUrl") or None
        thumbs = snippet.get("thumbnails") or {}
        avatar = next(
            (thumbs[k].get("url") for k in ("medium", "default", "high") if isinstance(thumbs.get(k), dict)), None
        )
        channel_id = str(item.get("id") or "")
        return account(
            PLATFORM_YOUTUBE,
            channel_id,
            username=handle,
            name=snippet.get("title"),
            url=f"https://www.youtube.com/{handle}" if handle else f"https://www.youtube.com/channel/{channel_id}",
            avatar=avatar,
            # A channel may hide its subscriber count: then there is none to show.
            **{
                STAT_FOLLOWERS: None if stats.get("hiddenSubscriberCount") else _int(stats.get("subscriberCount")),
                STAT_VIEWS: _int(stats.get("viewCount")),
                STAT_POSTS: _int(stats.get("videoCount")),
            },
        )


def _instagram_error(status: int, data: Any) -> SocialError:
    error = data.get("error") if isinstance(data, dict) else None
    if not isinstance(error, dict):
        return SocialError(f"Unexpected response from Instagram (HTTP {status})")
    message = str(error.get("message") or f"HTTP {status}")
    code = error.get("code")
    if code in (4, 17, 32, 613) or status == 429:
        return SocialRateLimitError(message)
    # Code 100 with subcode 33: the object cannot be loaded for lack of permission (the Page or the account was taken
    # from the token's user): new credentials are needed, as for a rejected token.
    if code == 100 and error.get("error_subcode") == 33:
        return SocialAuthError(message)
    if code in (10, 102, 190, 200) or error.get("type") == "OAuthException" or status in (401, 403):
        return SocialAuthError(message)
    return SocialError(message)


def is_facebook_token(token: str) -> bool:
    """A token of the Instagram API with Facebook Login (EAA…), not of the Instagram API with Instagram Login (IG…)."""
    return token.startswith("EAA")


def _instagram_account(data: dict[str, Any], account_id: Any) -> dict[str, Any]:
    username = data.get("username")
    return account(
        PLATFORM_INSTAGRAM,
        account_id,
        username=f"@{username}" if username else None,
        name=data.get("name") or username,
        url=f"https://www.instagram.com/{username}/" if username else None,
        avatar=data.get("profile_picture_url"),
        **{
            STAT_FOLLOWERS: _int(data.get("followers_count")),
            STAT_FOLLOWING: _int(data.get("follows_count")),
            STAT_POSTS: _int(data.get("media_count")),
        },
    )


class InstagramApi:
    """The counts of an Instagram Business or Creator account, with either login of the Instagram API:
    Instagram Login (a long-lived IG… token on graph.instagram.com, refreshed by the coordinator), or Facebook Login
    (an EAA… user or system user token on graph.facebook.com, the account then named by its id, ``user_id``)."""

    def __init__(self, session: aiohttp.ClientSession, token: str, user_id: str | None = None) -> None:
        self._session = session
        self.token = token
        self.user_id = user_id

    @property
    def facebook(self) -> bool:
        return is_facebook_token(self.token)

    @property
    def _bearer(self) -> dict[str, str]:
        # The Facebook Graph API takes the token in a header: it stays out of the URL.
        return {"Authorization": f"Bearer {self.token}"}

    async def get_account(self) -> dict[str, Any]:
        if self.facebook:
            if not self.user_id:
                raise InstagramAccountNotFoundError("No Instagram account chosen for this token")
            status, data = await _json(
                self._session,
                "GET",
                f"{FACEBOOK_GRAPH}/{self.user_id}",
                params={"fields": FACEBOOK_IG_FIELDS},
                headers=self._bearer,
            )
            if status != 200 or not isinstance(data, dict) or "error" in data:
                raise _instagram_error(status, data)
            return _instagram_account(data, data.get("id"))
        status, data = await _json(
            self._session, "GET", INSTAGRAM_ME, params={"fields": INSTAGRAM_FIELDS, "access_token": self.token}
        )
        if status != 200 or not isinstance(data, dict) or "error" in data:
            raise _instagram_error(status, data)
        return _instagram_account(data, data.get("user_id") or data.get("id"))

    async def linked_accounts(self) -> list[dict[str, Any]]:
        """Facebook Login: the Instagram professional accounts linked to the Pages the token manages (a system user's
        token: the Pages assigned to it in the business portfolio), with their counts."""
        found: dict[str, dict[str, Any]] = {}
        params = {"fields": f"instagram_business_account{{{FACEBOOK_IG_FIELDS}}}", "limit": "100"}
        # Page after page by the `after` cursor (not `paging.next`, a URL that may carry the token), bounded.
        for _ in range(FACEBOOK_MAX_PAGES):
            status, data = await _json(self._session, "GET", FACEBOOK_PAGES, params=params, headers=self._bearer)
            if status != 200 or not isinstance(data, dict) or "error" in data:
                raise _instagram_error(status, data)
            for page in data.get("data") or []:
                ig = page.get("instagram_business_account") if isinstance(page, dict) else None
                if isinstance(ig, dict) and ig.get("id"):
                    found.setdefault(str(ig["id"]), _instagram_account(ig, ig["id"]))
            paging = data.get("paging") if isinstance(data.get("paging"), dict) else {}
            after = (paging.get("cursors") or {}).get("after") if paging.get("next") else None
            if not after:
                break
            params = {**params, "after": str(after)}
        return list(found.values())

    async def refresh_token(self) -> tuple[str, int]:
        """A new long-lived token (60 days) and its lifetime in seconds. The token must be at least 24 hours old."""
        status, data = await _json(
            self._session,
            "GET",
            INSTAGRAM_REFRESH,
            params={"grant_type": "ig_refresh_token", "access_token": self.token},
        )
        if status != 200 or not isinstance(data, dict) or not data.get("access_token"):
            raise _instagram_error(status, data)
        self.token = str(data["access_token"])
        return self.token, int(data.get("expires_in") or 0)


class TikTokApi:
    """TikTok Display API: the counts of the account that granted user.info.stats to the app."""

    def __init__(self, session: aiohttp.ClientSession, client_key: str, client_secret: str, refresh_token: str) -> None:
        self._session = session
        self._client_key = client_key
        self._client_secret = client_secret
        self.refresh_token = refresh_token
        self.access_token: str | None = None
        self.scopes: set[str] = set()

    async def renew(self) -> dict[str, Any]:
        """A new access token (24 hours) from the refresh token. TikTok may send a new refresh token with it."""
        status, data = await _json(
            self._session,
            "POST",
            TIKTOK_TOKEN,
            data={
                "client_key": self._client_key,
                "client_secret": self._client_secret,
                "grant_type": "refresh_token",
                "refresh_token": self.refresh_token,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded", "Cache-Control": "no-cache"},
        )
        if not isinstance(data, dict):
            raise SocialError(f"Unexpected response from TikTok (HTTP {status})")
        if data.get("error") or not data.get("access_token"):
            message = str(data.get("error_description") or data.get("error") or f"HTTP {status}")
            if status == 429 or data.get("error") == "rate_limit_exceeded":
                raise SocialRateLimitError(message)
            if data.get("error") in (
                "invalid_grant",
                "invalid_client",
                "access_denied",
                "invalid_request",
            ) or status in (
                400,
                401,
                403,
            ):
                raise SocialAuthError(message)
            raise SocialError(message)
        self.access_token = str(data["access_token"])
        self.refresh_token = str(data.get("refresh_token") or self.refresh_token)
        self.scopes = {s.strip() for s in str(data.get("scope") or "").split(",") if s.strip()}
        if "user.info.stats" not in self.scopes and self.scopes:
            raise SocialAuthError("The TikTok token was not granted the user.info.stats scope")
        return data

    async def get_account(self) -> dict[str, Any]:
        if not self.access_token:
            await self.renew()
        fields = TIKTOK_FIELDS + ("," + TIKTOK_PROFILE_FIELDS if "user.info.profile" in self.scopes else "")
        status, data = await _json(
            self._session,
            "GET",
            TIKTOK_USER,
            params={"fields": fields},
            headers={"Authorization": f"Bearer {self.access_token}"},
        )
        error = data.get("error") if isinstance(data, dict) else None
        code = error.get("code") if isinstance(error, dict) else None
        if status != 200 or (code and code != "ok"):
            message = str((error or {}).get("message") or code or f"HTTP {status}")
            if code == "rate_limit_exceeded" or status == 429:
                raise SocialRateLimitError(message)
            if code in ("access_token_invalid", "scope_not_authorized", "scope_permission_missed") or status in (
                401,
                403,
            ):
                # The access token ended early (revoked, app changed): the coordinator renews it once, then asks.
                self.access_token = None
                raise SocialAuthError(message)
            raise SocialError(message)
        user = ((data or {}).get("data") or {}).get("user") or {}
        username = user.get("username")
        return account(
            PLATFORM_TIKTOK,
            user.get("open_id"),
            username=f"@{username}" if username else None,
            name=user.get("display_name") or username,
            url=user.get("profile_deep_link") or (f"https://www.tiktok.com/@{username}" if username else None),
            avatar=user.get("avatar_url"),
            **{
                STAT_FOLLOWERS: _int(user.get("follower_count")),
                STAT_FOLLOWING: _int(user.get("following_count")),
                STAT_LIKES: _int(user.get("likes_count")),
                STAT_POSTS: _int(user.get("video_count")),
            },
        )
