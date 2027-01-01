# ha-social-stats

<!-- ha-marketplace:exclude-start -->
[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![HACS Validation](https://github.com/juju35/ha-social-stats/actions/workflows/hacs.yml/badge.svg)](https://github.com/juju35/ha-social-stats/actions/workflows/hacs.yml)
[![Validate](https://github.com/juju35/ha-social-stats/actions/workflows/validate.yml/badge.svg)](https://github.com/juju35/ha-social-stats/actions/workflows/validate.yml)
[![Lint](https://github.com/juju35/ha-social-stats/actions/workflows/lint.yml/badge.svg)](https://github.com/juju35/ha-social-stats/actions/workflows/lint.yml)
[![Release](https://img.shields.io/github/v/release/juju35/ha-social-stats)](https://github.com/juju35/ha-social-stats/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/juju35/ha-social-stats/blob/main/LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/julienstep9)
<!-- ha-marketplace:exclude-end -->

<p align="center"><img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/custom_components/social_stats/brand/icon.png" alt="Social Stats" width="120"></p>

<p align="center">💛 <b>Free and open source.</b> Support my work with a coffee or a <a href="https://github.com/juju35/ha-social-stats">star on GitHub ⭐</a><br>
<a href="https://buymeacoffee.com/julienstep9"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="36"></a></p>

<p align="center">
  <a href="https://www.youtube.com"><img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/images/youtube.svg" alt="YouTube" height="32"></a>&nbsp;&nbsp;&nbsp;
  <a href="https://www.instagram.com"><img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/images/instagram.svg" alt="Instagram" height="32"></a>&nbsp;&nbsp;&nbsp;
  <a href="https://www.tiktok.com"><img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/images/tiktok.svg" alt="TikTok" height="32"></a>
</p>

Home Assistant integration that follows the followers of your **YouTube**, **Instagram** and **TikTok** accounts, with Lovelace cards included: the total and its change over 24 hours, 7 days or 30 days under an animated creator corner, one tile per account with its goal and its curve.

[![Open your Home Assistant instance and open a repository inside the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=juju35&repository=ha-social-stats&category=integration)

<img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/card.png" alt="social-card" width="380">

## Features

- One config entry per account: a **YouTube channel** (any public channel, with an API key), an **Instagram** Business or Creator account, a **TikTok** account
- Sensors per account: **Followers** (*Subscribers* on YouTube), and what the platform gives besides — views and videos (YouTube), following and posts (Instagram), following, likes and videos (TikTok); the counts are measurements, so Home Assistant keeps their long-term statistics
- Tokens renewed on their own: the Instagram long-lived token is refreshed every day (it would end after 60 days), the TikTok access token every 24 hours, and a refresh token TikTok rotates is saved
- A failed update (quota, timeout) keeps the last counts instead of turning the sensors unavailable, which would break the curves; a rejected key or token asks for new credentials in **Settings → Repairs**
- `social_stats.refresh` action to fetch the counts now (throttled: two calls closer than 2 minutes reuse the first)
- `custom:social-card` card, **shipped with the integration** and loaded automatically: the total of the followers and its change, a **24 h / 7 d / 30 d** switch, then one tile per account with its change, a second figure (views, likes or posts), its **goal** and a curve at its foot
- The header plays the status of the period: hearts, +1 and play bubbles rise from the phone while the followers grow, grey hearts fall when they decline, the phone films quietly when nothing moves, and it is off without data
- A tile opens a **detail popup** at the top of the card: a larger curve, the average gain per day, the best day, how many days to the goal at the current pace, and a link to the profile
- The goal is the next round figure (15K after 12.3K…), or the one you set per account
- `custom:social-mini-card` compact card: one account on the illustrated banner, with a button to open the full card
- **Night mode** of the illustration: stars, moon and a brighter ring light; it comes with the dark theme of Home Assistant, or is forced with `illustration_theme`
- The cards also take the numeric sensors of other integrations (`accounts`), with their own platform, name and goal
- Diagnostics download with every key, token and secret redacted
- Keys and tokens entered in the UI, never in YAML
- English, French, German, Spanish, Serbian (Cyrillic and Latin), Italian, Dutch, Portuguese, Polish, Romanian, Danish, Swedish, Bulgarian, Russian, Ukrainian, Hungarian, Slovak, Czech, Slovenian, Latvian and Greek

## Prerequisites

- Home Assistant 2024.12 or later
- **YouTube**: an API key of a Google Cloud project with the **YouTube Data API v3** enabled (free: one update costs 1 unit of the 10,000 daily units)
- **Instagram**: a **Business or Creator** account and a Meta app with the **Instagram API** — an access token of *Instagram Login* (`IG…`) or of *Facebook Login* / Unified Login (`EAA…`, the default of new apps with a business portfolio)
- **TikTok**: an app on the TikTok developer portal with **Login Kit** and the `user.info.stats` scope — its client key and secret, and a refresh token of your account

<!-- ha-marketplace:exclude-start -->
## Installation

### Via the Marketplace (recommended)

Click the button below to add the repository directly:

[![Add to the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=juju35&repository=ha-social-stats&category=integration)

Then click **Install** and restart Home Assistant.

Or manually:

1. Open **Settings → Marketplace → Add from link** (top right; this needs a GitHub account connected)
2. Add `https://github.com/juju35/ha-social-stats` — Type: **Integration**
3. Open **Social Stats** and click **Install**
4. Restart Home Assistant

The cards are **part of the integration**: at startup they are added to the dashboard resources (`/social_stats_static/social-card.js`, module). After an install or an update, restart Home Assistant and refresh the browser (clear the companion app cache if needed).

If your dashboards are in YAML mode, the cards are loaded on every page without going through the resources.

### Manual

Copy `custom_components/social_stats/` to `/config/custom_components/social_stats/`, then restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Configuration

### Integration

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=social_stats)

**Settings → Devices & services → Add integration → Social Stats**, then pick the platform. Add one entry per account.

#### YouTube

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project, enable **YouTube Data API v3** (*APIs & Services → Library*), then create an **API key** (*Credentials*). Restricting the key to this API is a good idea.
2. Paste the key and the channel: its `@handle`, its ID (`UC…`) or its URL.

YouTube rounds the subscriber counts it publishes (3 significant figures above 1,000), so the change of a small period may show in steps. A channel that hides its subscriber count has no Subscribers value.

#### Instagram

1. Switch the account to a **Business** or **Creator** account (Instagram app → *Settings → Account type*).
2. On [developers.facebook.com](https://developers.facebook.com/apps), create an app with the **Instagram** use case (*Instagram API with Instagram Login*), add your account as an Instagram tester and accept the invitation in the Instagram app.
3. In *API setup with Instagram login*, **Generate token** for your account, and paste it in Home Assistant.

An app in development mode is enough for your own accounts: no app review is needed. The token is refreshed every day once it is 24 hours old.

**With Facebook Login (Unified Login)** — what Meta offers by default to a new app attached to a business portfolio:

**Without a Facebook Page:** if the system user has direct access to the professional Instagram account, paste the `EAA…` token and the numeric **Instagram account ID** shown under the username in Meta. Use the Instagram account ID, not the business portfolio ID or the username. Social Stats checks the account directly without listing Pages. Reconfigure and reauthentication reuse the saved account ID.

**With a Facebook Page:** leave the account ID blank for automatic discovery.

1. Link the Instagram professional account to a Facebook Page of the portfolio.
2. In *Business settings → Users → System users*, add a system user, assign it the app and the Page, and **Generate new token** with `instagram_basic` and `pages_show_list` (plus `business_management`), expiring **Never**.
3. Paste the token (`EAA…`) in Home Assistant. When it reaches several Instagram accounts, pick the one to follow (the accounts already added are not offered again); add one entry per account.

A system user's token does not end, so it is not refreshed. A Facebook user token (60 days) works too, but asks for a new one when it ends. An existing entry moves from one login to the other, for the same account and with its history, with **Reconfigure** in the entry's menu (*Settings → Devices & services → Social Stats*): paste the new token. Reconfigure also takes a new YouTube key or new TikTok tokens at any time.

#### TikTok

1. On [developers.tiktok.com](https://developers.tiktok.com/), create an app with **Login Kit** and the scopes `user.info.basic` and `user.info.stats` (`user.info.profile` adds the username and the profile link).
2. Authorize the app with your account (OAuth) and get a **refresh token** — in sandbox mode, add your account as a target user.
3. Paste the client key, the client secret and the refresh token in Home Assistant.

The access token is renewed every 24 hours; when TikTok sends a new refresh token, it replaces the old one. Outside sandbox mode, TikTok may ask to review the app.

Options (**Configure** button):

| Option | Default | Description |
|---|---|---|
| Update interval | 30 min | How often the counts are fetched; 15 minutes at least |

### Card

Add the **Social Stats** card from the card picker: every option is set in the visual editor, except `accounts`. Without `accounts`, the card shows every account of the integration. In YAML:

```yaml
type: custom:social-card
period: 7d
```

| Option | Default | Description |
|---|---|---|
| `accounts` | every account of the integration | *YAML only.* The followers sensors to show, in order: entity ids, or objects with `entity` and, optionally, `name`, `platform` (`youtube`, `instagram`, `tiktok`, `twitch`, `mastodon`), `goal`, `secondary` (a metric below) or `secondary_entity`, and `color` |
| `title` | Social networks (translated) | Title of the card |
| `period` | `7d` | Period of the changes and curves at first: `24h`, `7d` or `30d` (the switch in the card changes it) |
| `secondary_metric` | `auto` | Second figure of the tiles: `auto` (views on YouTube, posts on Instagram, likes on TikTok), `views`, `likes`, `posts`, `following` or `none` |
| `show_title` | `true` | Show the title |
| `show_refresh` | `true` | Refresh button (calls `social_stats.refresh`) |
| `show_goal` | `true` | Goal and its progress bar on the tiles |
| `illustration` | `true` | Animated creator corner as header |
| `animations` | `true` | The animations and the transitions: `false` stops everything that moves in this card, as the reduced motion setting of the system does for all of them |
| `illustration_background` | `true` | `false` keeps the corner without the sky, on the card's own background |
| `illustration_theme` | `auto` | `auto` (Home Assistant's theme), `day` or `night` |
| `language` | Home Assistant's | Force a language of the card |

The changes, the curves and the popup's figures come from the history of the sensors (recorder), read once the card is on screen and shared by the cards of the page.

A sensor of another integration works too:

```yaml
type: custom:social-card
accounts:
  - sensor.youtube_maker_lab_subscribers
  - entity: sensor.twitch_followers
    platform: twitch
    name: Live
    goal: 5000
```

<img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/card-dark.png" alt="social-card, dark" width="380">

A tile opens the detail popup:

<img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/card-popup.png" alt="detail popup" width="380"> <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/card-popup-dark.png" alt="detail popup, dark" width="380">

Without the illustration (`illustration: false`):

<img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/card-classic.png" alt="classic header" width="380"> <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/card-classic-dark.png" alt="classic header, dark" width="380">

### Mini card

One account on the illustrated banner: its name, its followers, their change over the period and the status pill. The button at the top right opens the full card in place; a click outside the card folds it back.

```yaml
type: custom:social-mini-card
entity: sensor.instagram_maker_lab_followers
```

`entity` picks the account (else the first one); it takes the same options as `custom:social-card` (set in the same visual editor); `period`, `secondary_metric`, `show_goal` and `show_refresh` apply to the full view, `illustration`, `illustration_background` and `illustration_theme` to both.

<img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/mini-card.png" alt="social-mini-card" width="300"> <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/mini-card-dark.png" alt="social-mini-card, dark" width="300">

Unfolded:

<img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/mini-card-zoom.png" alt="social-mini-card unfolded" width="380"> <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/mini-card-zoom-dark.png" alt="social-mini-card unfolded, dark" width="380">

### Animations

The header follows the status of the period:

| Status | Light | Dark |
|---|---|---|
| Growing: hearts, +1 and play bubbles rise from the phone | <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/scene-up.gif" alt="growing" width="320"> | <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/scene-up-dark.gif" alt="growing, dark" width="320"> |
| Stable: the phone films, the ring light breathes | <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/scene-flat.gif" alt="stable" width="320"> | <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/scene-flat-dark.gif" alt="stable, dark" width="320"> |
| Declining: grey hearts fall | <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/scene-down.gif" alt="declining" width="320"> | <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/scene-down-dark.gif" alt="declining, dark" width="320"> |
| No data: the phone is off | <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/scene-idle.gif" alt="no data" width="320"> | <img src="https://raw.githubusercontent.com/juju35/ha-social-stats/main/screenshots/scene-idle-dark.gif" alt="no data, dark" width="320"> |

## Actions

```yaml
action: social_stats.refresh
data:
  config_entry_id: 0123456789abcdef  # optional: every account when left out
```

## Development

The cards' source is split into ES modules under `src/social-card/` (entry `src/social-card/index.js`). `node scripts/build-frontend.mjs` assembles them into `custom_components/social_stats/frontend/social-card.js`, which is not committed: build it before the tests, the screenshots and the release (modules share one scope once assembled, so top-level names stay unique; a new module must be listed in `index.js`).

```bash
npm ci && node scripts/build-frontend.mjs
pip install -r requirements_test.txt && pytest
pip install playwright==1.64.1 && playwright install chromium
python scripts/screenshots.py   # renders the stills and one GIF per scene, light and dark (needs ffmpeg), into screenshots/
```

Python tests live in `tests/` (pytest); the cards' JavaScript tests live in `test/` (`node --test test/*.test.mjs`).

### Releasing

1. Bump the version in `custom_components/social_stats/manifest.json` and `SOCIAL_CARD_VERSION` in `src/social-card/card-picker.js`
2. Add a `## <version>` section at the top of [CHANGELOG.md](https://github.com/juju35/ha-social-stats/blob/main/CHANGELOG.md)
3. Merge to `main`, then run the **Release** workflow by hand (`gh workflow run release.yml`): it creates the tag and the GitHub release with the changelog sections as notes

## Translations

The integration and the cards follow the language of Home Assistant (the cards' `language` option can force another one). Currently supported:

| Language | Code |
|---|---|
| English | `en` |
| Français | `fr` |
| Deutsch | `de` |
| Español | `es` |
| Српски | `sr` |
| Srpski (latinica) | `sr-Latn` |
| Italiano | `it` |
| Nederlands | `nl` |
| Português (Portugal) | `pt` |
| Polski | `pl` |
| Română | `ro` |
| Dansk | `da` |
| Svenska | `sv` |
| Български | `bg` |
| Русский | `ru` |
| Українська | `uk` |
| Magyar | `hu` |
| Slovenčina | `sk` |
| Čeština | `cs` |
| Slovenščina | `sl` |
| Latviešu | `lv` |
| Ελληνικά | `el` |

Brazilian Portuguese (`pt-BR`): the integration has its own texts; the cards use the European Portuguese ones.

Contributions for additional languages are welcome!

## License

[MIT](https://github.com/juju35/ha-social-stats/blob/main/LICENSE)

YouTube, Instagram and TikTok are trademarks of their owners; this project is not affiliated with them. The brand logos of this README come from [Simple Icons](https://simpleicons.org) (CC0).

## Support

If you find this project useful, you can support its development:

<a href="https://buymeacoffee.com/julienstep9"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="50"></a>
