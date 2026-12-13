"""Mock answers of the three platforms, shared by the tests."""

from homeassistant.const import CONF_ACCESS_TOKEN, CONF_API_KEY

from custom_components.social_stats.const import (
    CONF_CHANNEL_ID,
    CONF_CLIENT_KEY,
    CONF_CLIENT_SECRET,
    CONF_PLATFORM,
    CONF_REFRESH_TOKEN,
)

CHANNEL_ID = "UCabcdefghijklmnopqrstuv"

YOUTUBE_OK = {
    "items": [
        {
            "id": CHANNEL_ID,
            "snippet": {
                "title": "Maker Lab",
                "customUrl": "@makerlab",
                "thumbnails": {"default": {"url": "https://yt3.example/avatar.jpg"}},
            },
            "statistics": {
                "subscriberCount": "12340",
                "viewCount": "1482300",
                "videoCount": "214",
                "hiddenSubscriberCount": False,
            },
        }
    ]
}
YOUTUBE_BAD_KEY = {"error": {"code": 400, "message": "API key not valid.", "errors": [{"reason": "keyInvalid"}]}}
YOUTUBE_QUOTA = {"error": {"code": 403, "message": "Quota exceeded.", "errors": [{"reason": "quotaExceeded"}]}}

INSTAGRAM_OK = {
    "user_id": "17841400000000000",
    "id": "17841400000000000",
    "username": "maker.lab",
    "name": "Maker Lab",
    "profile_picture_url": "https://ig.example/avatar.jpg",
    "followers_count": 20610,
    "follows_count": 312,
    "media_count": 486,
}
INSTAGRAM_BAD_TOKEN = {"error": {"message": "Error validating access token", "type": "OAuthException", "code": 190}}
FACEBOOK_IG = {k: v for k, v in INSTAGRAM_OK.items() if k != "user_id"}
FACEBOOK_PAGES_ONE = {"data": [{"id": "1001", "instagram_business_account": FACEBOOK_IG}, {"id": "1002"}]}
FACEBOOK_PAGES_TWO = {
    "data": [
        {"id": "1001", "instagram_business_account": FACEBOOK_IG},
        {
            "id": "1003",
            "instagram_business_account": {
                **FACEBOOK_IG,
                "id": "17841400000000001",
                "username": "maker.shop",
                "name": "Maker Shop",
            },
        },
    ]
}
INSTAGRAM_REFRESHED = {"access_token": "ig-token-2", "token_type": "bearer", "expires_in": 5184000}

TIKTOK_TOKEN_OK = {
    "access_token": "act.1",
    "expires_in": 86400,
    "open_id": "open-123",
    "refresh_expires_in": 31536000,
    "refresh_token": "rft.rotated",
    "scope": "user.info.basic,user.info.stats,user.info.profile",
    "token_type": "Bearer",
}
TIKTOK_USER_OK = {
    "data": {
        "user": {
            "open_id": "open-123",
            "display_name": "Maker Lab",
            "username": "makerlab",
            "avatar_url": "https://tt.example/avatar.jpg",
            "follower_count": 25480,
            "following_count": 41,
            "likes_count": 1120000,
            "video_count": 97,
        }
    },
    "error": {"code": "ok", "message": "", "log_id": "x"},
}

YOUTUBE_DATA = {CONF_PLATFORM: "youtube", CONF_API_KEY: "yt-key", CONF_CHANNEL_ID: CHANNEL_ID}
INSTAGRAM_DATA = {CONF_PLATFORM: "instagram", CONF_ACCESS_TOKEN: "ig-token"}
FACEBOOK_DATA = {CONF_PLATFORM: "instagram", CONF_ACCESS_TOKEN: "EAAsystem", "instagram_id": "17841400000000000"}
TIKTOK_DATA = {CONF_PLATFORM: "tiktok", CONF_CLIENT_KEY: "ck", CONF_CLIENT_SECRET: "cs", CONF_REFRESH_TOKEN: "rft.1"}
