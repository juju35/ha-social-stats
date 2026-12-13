"""Constants for the Social Stats integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "social_stats"

PLATFORM_YOUTUBE: Final = "youtube"
PLATFORM_INSTAGRAM: Final = "instagram"
PLATFORM_TIKTOK: Final = "tiktok"
PLATFORM_NAMES: Final = {PLATFORM_YOUTUBE: "YouTube", PLATFORM_INSTAGRAM: "Instagram", PLATFORM_TIKTOK: "TikTok"}

CONF_PLATFORM: Final = "platform"
# YouTube: an API key of the YouTube Data API v3 and a channel (its UC… id, its @handle or its URL).
CONF_CHANNEL: Final = "channel"
CONF_CHANNEL_ID: Final = "channel_id"
# Instagram: a long-lived token of the Instagram API with Instagram Login (Business or Creator account), or a token of
# the Instagram API with Facebook Login (EAA…) and the id of the Instagram account it reads.
CONF_INSTAGRAM_ID: Final = "instagram_id"
# TikTok: the app's client key and secret, and a refresh token of the account (scope user.info.stats).
CONF_TOKEN_EXPIRES_AT: Final = "token_expires_at"
CONF_TOKEN_REFRESHED_AT: Final = "token_refreshed_at"
CONF_CLIENT_KEY: Final = "client_key"
CONF_CLIENT_SECRET: Final = "client_secret"
CONF_REFRESH_TOKEN: Final = "refresh_token"
CONF_REFRESH_EXPIRES_AT: Final = "refresh_expires_at"

CONF_SCAN_INTERVAL: Final = "scan_interval"
DEFAULT_SCAN_INTERVAL: Final = 30
MIN_SCAN_INTERVAL: Final = 15
MAX_SCAN_INTERVAL: Final = 720

# Instagram long-lived tokens live 60 days and can be refreshed once they are 24 hours old: refreshed once a day, so
# a token never comes close to its end while Home Assistant runs.
INSTAGRAM_REFRESH_EVERY: Final = timedelta(days=1)
# TikTok access tokens live 24 hours: renewed this long before they end.
TIKTOK_ACCESS_MARGIN: Final = timedelta(minutes=10)
# social_stats.refresh is open to every user: two calls closer than this reuse the last fetch.
MIN_MANUAL_REFRESH: Final = timedelta(minutes=2)

SERVICE_REFRESH: Final = "refresh"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"

# Keys of the stats every platform maps its answer to (None when the platform does not give it).
STAT_FOLLOWERS: Final = "followers"
STAT_FOLLOWING: Final = "following"
STAT_POSTS: Final = "posts"
STAT_VIEWS: Final = "views"
STAT_LIKES: Final = "likes"

# Which stats each platform gives, in the order of the sensors.
PLATFORM_STATS: Final = {
    PLATFORM_YOUTUBE: (STAT_FOLLOWERS, STAT_VIEWS, STAT_POSTS),
    PLATFORM_INSTAGRAM: (STAT_FOLLOWERS, STAT_FOLLOWING, STAT_POSTS),
    PLATFORM_TIKTOK: (STAT_FOLLOWERS, STAT_FOLLOWING, STAT_LIKES, STAT_POSTS),
}

FRONTEND_URL: Final = "/social_stats_static"
CARD_FILENAME: Final = "social-card.js"
