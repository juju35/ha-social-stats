# Changelog

## 1.0.2 - 2026-12-10

### Fixes
- Status pill: a title cut by less than a pixel is now seen — its whole width is measured from its text (fractional), not from the whole-pixel scroll and client widths.

## 1.0.1 - 2026-12-06

### Fixes

- Load the history as soon as the accounts' sensors appear, when the card was on screen before them (Home Assistant starting, an entry still loading): the changes and curves stayed empty until the page was reloaded
- Name the network in each tile's accessible label, so that accounts sharing a name can be told apart

## 1.0.0 - 2026-12-06

### Features

- Social Stats integration: one entry per YouTube channel (API key), Instagram Business or Creator account (long-lived token) or TikTok account (Login Kit refresh token)
- Followers sensor per account (Subscribers on YouTube) with the account and its other counts as attributes, plus views and videos (YouTube), following and posts (Instagram), following, likes and videos (TikTok)
- Instagram token refreshed every day, TikTok access token renewed every 24 hours and its rotated refresh token saved; a rejected key or token starts a reauthentication
- A failed update keeps the last counts (`stale` attribute) instead of turning the sensors unavailable
- `social_stats.refresh` action, throttled to one fetch every 2 minutes per account
- `custom:social-card`: animated creator corner following the status of the period, total and its change over 24 h / 7 d / 30 d, one tile per account with its change, second figure, goal and curve, detail popup with average per day, best day and days to the goal
- `custom:social-mini-card`: one account on the illustrated banner, unfolding into the full card
- Diagnostics with keys, tokens and secrets redacted
- Translations in 22 languages (and Brazilian Portuguese for the integration)
