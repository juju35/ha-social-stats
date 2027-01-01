# Changelog

## 1.5.0 - 2027-01-01

### Features
- **`animations: false`**: stops everything that moves in one card, its animations and its transitions, and keeps its states and its buttons. In YAML and in the visual editor, for the full card and the mini card. Nothing changes without it, and the reduced motion setting of the system still stops them everywhere.

### Performance
- The JavaScript files of the release are minified: they are about a quarter smaller, so dashboards download and read them faster. Nothing else changes.
- The card shows faster the first time after an update, away from home above all: Home Assistant now sends the files of the integration compressed, 30 KB instead of 110 KB

## 1.4.1 - 2026-12-27

### Fixes
- With the classic header (`illustration: false`), a page scrolled to its end no longer moves up when the card is drawn again.

## 1.4.0 - 2026-12-22

### Features
- Add detail to the social dashboard in the illustrated header.

## 1.3.2 - 2026-12-20

### Maintenance
- Tests: the entry reloaded by a successful reauthentication or reconfiguration is unloaded at the end of the test, so that its refresh timer no longer lingers.

## 1.3.1 - 2026-12-16

### Fixes
- Unified Login without a Facebook Page: supply the Instagram account ID with the EAA… token. Reauthentication and reconfiguration also read the known account directly (#12).

## 1.3.0 - 2026-12-13

### Features
- Instagram: the **Instagram API with Facebook Login** (Meta's Unified Login, the default of new apps attached to a business portfolio) is supported besides Instagram Login — paste its `EAA…` token (best a system user's token that never expires): the Instagram accounts linked to its Pages are found on graph.facebook.com, picked from a list when there are several, and read with the token in a header, never in the URL; it is not refreshed; the accounts already added are not offered again. A token that lost access to the account (Graph error 100/33) asks for new credentials.
- **Reconfigure**: new credentials for an entry at any time, e.g. to move an Instagram entry from Instagram Login to Facebook Login, keeping the account and its history (#10).

## 1.2.1 - 2026-12-13

### Fixes
- The card takes the colour of the new integration icon's family (`#ea5f9f`, was `#c2185b`): its header pastille and accent match the icon and the project's tile on the showcase site.

## 1.2.0 - 2026-12-13

### Features
- The card header icon is now `mdi:account-multiple-plus`, the pictogram of the new integration icon (was `mdi:account-group`).

## 1.1.0 - 2026-12-13

### Features
- New icon, in the shared style of the ha-* integrations: a rounded tile in the colour of its family, a white pictogram that says what it does and a round badge for the detail (mdi:account-multiple + mdi:trending-up).

## 1.0.3 - 2026-12-10

### Fixes
- Translations: a card built while its language was still loading — not yet in the page (masonry view, a view kept in cache, a cold start of the iOS app) — is now redrawn in its language once the file is in, instead of staying in English. A language file that fails to load is fetched again after 1, 2, 4, 8 then 16 s, and the language picked in Home Assistant is fetched at once along with the page's.
- Buttons follow the charter of the ha-* cards: the popup's *Open profile* action and the period picked are an accent outline on a see-through face (no filled button), the text buttons 13 px with an 18 px radius.
- Visual editor: the option labels are translated again once the language's file is in.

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
