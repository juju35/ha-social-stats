// ── social-card ───────────────────────────────────────────────────────────────
// The followers of the accounts under an animated creator's corner: the total and its change over the period
// (24 h, 7 days, 30 days), then one tile per account with its change, a second figure, its goal and its curve.
// A tile opens a detail popup at the top of the card. The header is built once and patched in place, so that a state
// update never restarts the scene's animations nor moves the dashboard.
import { SOCIAL_ACCENT, SOCIAL_ICON } from "./header-icon.js";
import { SOCIAL_DEFAULTS, SOCIAL_PERIODS } from "./i18n-helpers.js";
import {
  socialAccountsOf,
  socialAutoGoal,
  socialCompact,
  socialErrorText,
  socialEsc,
  socialFindAccounts,
  socialFmt,
  socialFull,
  socialGlyph,
  socialLocale,
  socialMorph,
  socialNight,
  socialPercent,
  socialReadAccount,
  socialSafeUrl,
  socialSigned,
  socialT,
  socialTextWidth,
  socialWatchOutside,
} from "./helpers.js";
import { SOCIAL_HISTORY_TTL, socialBestDay, socialEta, socialFetchHistory, socialPath, socialPeriodStats, socialStatus } from "./history.js";
import { socialScene, socialStatusColor } from "./illustration.js";

export var socialUid = 0;

export class SocialCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement('social-card-editor');
  }

  static getStubConfig() {
    // No accounts listed: the card shows every account of the integration.
    return {};
  }

  setConfig(config) {
    if (config?.accounts !== undefined && !Array.isArray(config.accounts)) throw new Error('"accounts" must be a list');
    this._config = Object.assign({}, SOCIAL_DEFAULTS, config || {});
    if (!SOCIAL_PERIODS.includes(this._config.period)) this._config.period = SOCIAL_DEFAULTS.period;
    this._period = this._config.period;
    this.toggleAttribute?.('hide-title', this._config.show_title === false);
    this._headerKey = null;
    if (this._hass) {
      this._render();
      this._reloadIfAccountsChanged();
    }
  }

  set hass(hass) {
    var first = !this._hass;
    this._hass = hass;
    if (!this._config) return;
    var sig = this._signature(hass);
    if (first || sig !== this._sig) {
      this._sig = sig;
      this._render();
    }
    // The history is fetched again once it is older than its TTL (shared by the cards of the page), or at once when
    // the accounts changed (another `accounts`, a new account of the integration).
    if (this._visible && this._historyAt && Date.now() - this._historyAt > SOCIAL_HISTORY_TTL) this._loadHistory();
    else this._reloadIfAccountsChanged();
  }

  // The entities whose history the card needs, as one key.
  _historyKey() {
    return this._accounts()
      .map((a) => a.entity)
      .filter((id) => this._hass?.states?.[id])
      .join('|');
  }

  // Also the first load: a card visible before its sensors exist (Home Assistant starting, an entry still loading)
  // asked for nothing, and loads its history as soon as they appear.
  _reloadIfAccountsChanged() {
    if (!this._visible) return;
    var key = this._historyKey();
    if (key && key !== this._historyIds) this._loadHistory();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    this._onOutside = this._onOutside || (() => {
      if (this._open === null || this._open === undefined) return;
      this._open = null;
      this._render();
    });
    (this._outsideWatch = this._outsideWatch || socialWatchOutside(this, () => this._onOutside())).on();
    // The history waits until the card is on screen.
    if (typeof IntersectionObserver === 'function') {
      this._io = this._io || new IntersectionObserver((entries) => {
        if (!entries.some((e) => e.isIntersecting)) return;
        this._visible = true;
        if (!this._history || Date.now() - (this._historyAt || 0) > SOCIAL_HISTORY_TTL) this._loadHistory();
      });
      this._io.observe(this);
    } else {
      this._visible = true;
      this._loadHistory();
    }
    // A new width: the status pill is fitted again.
    if (typeof ResizeObserver === 'function') {
      this._resize = this._resize || new ResizeObserver(() => this._fitPill());
      this._resize.observe(this);
    }
    // Back on the page after leaving it: drawn again in its default state.
    if (this._left && this._hass && this._config) this._render();
    this._left = false;
  }

  disconnectedCallback() {
    this._outsideWatch?.off();
    this._io?.disconnect();
    this._resize?.disconnect();
    this._visible = false;
    // Left (another view, a conditional card hidden): the popup closes without doing anything.
    this._left = true;
    this._open = null;
  }

  getCardSize() {
    return this._compact() ? 2 : 3 + this._accounts().length;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: 'auto' };
  }

  // The full card; the mini card is compact until its detail button unfolds it.
  _compact() {
    return false;
  }

  // Without `accounts`, the integration's accounts found are kept until the entity registry changes.
  _accounts() {
    var c = this._config || {};
    if ((Array.isArray(c.accounts) && c.accounts.length) || c.entity) return socialAccountsOf(c, this._hass);
    if (this._autoReg !== this._hass?.entities || !this._auto || this._auto.some((id) => !this._hass?.states?.[id])) {
      this._autoReg = this._hass?.entities;
      this._auto = socialFindAccounts(this._hass);
    }
    return this._auto.map((id) => ({ entity: id }));
  }

  _signature(hass) {
    return this._accounts()
      .map((a) => {
        var st = hass.states[a.entity];
        var other = a.secondary_entity ? hass.states[a.secondary_entity]?.state : '';
        var at = st?.attributes || {};
        // The second figures are attributes of the followers sensor: they change without its state.
        return `${a.entity}=${st ? st.state : '∅'}|${at.stale ? 1 : 0}|${other}|${at.views}|${at.likes}|${at.posts}|${at.following}`;
      })
      .join(';') + `#${hass.themes?.darkMode ? 1 : 0}#${hass.locale?.language || hass.language || ''}`;
  }

  _loadHistory() {
    var hass = this._hass;
    var ids = this._accounts().map((a) => a.entity).filter((id) => hass?.states?.[id]);
    if (!hass?.callWS || !ids.length) return;
    var key = ids.join('|');
    this._historyIds = key;
    this._historyAt = Date.now();
    socialFetchHistory(hass, ids)
      .then((data) => {
        if (this._historyIds !== key) return;
        this._history = data;
        this._historyError = false;
        this._render();
      })
      .catch(() => {
        if (this._historyIds !== key) return;
        this._historyError = true;
        this._render();
      });
  }

  // Everything drawn, worked out once per render.
  _model() {
    var c = this._config;
    var hass = this._hass;
    var now = Date.now();
    var accounts = this._accounts().map((acc) => {
      var a = socialReadAccount(acc, hass, c);
      var points = this._history?.[a.entity] || [];
      a.stats = this._history && a.available ? socialPeriodStats(points, a.value, this._period, now) : null;
      a.delta = a.stats ? a.stats.delta : null;
      a.goal = a.goal || (a.value !== null ? socialAutoGoal(a.value) : null);
      var month = this._history && a.available ? socialPeriodStats(points, a.value, '30d', now) : null;
      a.perDay = month?.perDay ?? null;
      a.best = this._history && a.available ? socialBestDay(points, a.value, now) : null;
      a.eta = socialEta(a.goal, a.value, a.perDay);
      a.status = !a.available ? 'unknown' : socialStatus([a.delta]);
      return a;
    });
    var shown = accounts.filter((a) => a.available);
    var total = shown.length ? shown.reduce((s, a) => s + a.value, 0) : null;
    var deltas = shown.map((a) => a.delta);
    var known = deltas.filter((d) => d !== null);
    var delta = known.length ? known.reduce((s, d) => s + d, 0) : null;
    return {
      accounts: accounts,
      total: total,
      delta: delta,
      status: socialStatus(deltas),
      base: total !== null && delta !== null ? total - delta : null,
    };
  }

  _t() {
    return socialT(this._hass, this._config);
  }

  _locale() {
    return socialLocale(this._hass, this._config);
  }

  _ensureShell() {
    if (this._root) return;
    this._root = this.attachShadow({ mode: 'open' });
    this._root.innerHTML =
      `<style>${SocialCard._styles()}</style>` +
      '<ha-card><div class="header"></div><div class="body"></div><div class="popup" hidden></div></ha-card>';
    var body = this._root.querySelector('.body');
    body.addEventListener('click', this._onBodyClick.bind(this));
    body.addEventListener('keydown', this._onBodyKeydown.bind(this));
    var popup = this._root.querySelector('.popup');
    popup.addEventListener('click', (ev) => {
      if (ev.target.closest?.('.close')) {
        ev.stopPropagation();
        this._open = null;
        this._render();
      }
    });
    popup.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        this._open = null;
        this._render();
      }
    });
  }

  _render() {
    if (!this._config || !this._hass) return;
    this._ensureShell();
    var t = this._t();
    var m = this._model();
    this._renderHeader(t, m);
    this._renderBody(t, m);
    this._renderPopup(t, m);
  }

  _periodLabel(t, p) {
    return t[`period_${p}`] || p;
  }

  _renderHeader(t, m) {
    var c = this._config;
    var header = this._root.querySelector('.header');
    var compact = this._compact();
    var hero = c.illustration !== false;
    var canRefresh = c.show_refresh !== false && m.accounts.some((a) => a.integration);
    var key = [hero, compact, canRefresh, t.refresh, t.show_full].join('|');
    if (this._headerKey !== key || !header.querySelector('.head')) {
      this._headerKey = key;
      header.className = hero ? 'header hero' : 'header';
      header.innerHTML =
        (hero ? `${socialScene(this._uid || (this._uid = ++socialUid))}<div class="floor"></div>` : '') +
        '<div class="head"><div class="logo"></div><div class="titles"><div class="trow"><div class="name"></div>' +
        '<span class="chip st"><span class="dot"></span><span class="txt"></span></span></div>' +
        '<div class="sub count"></div><div class="sub error" hidden></div></div></div>' +
        '<div class="buttons">' +
        (canRefresh && !compact
          ? `<button class="hbtn refresh-btn" aria-label="${socialEsc(t.refresh)}" title="${socialEsc(t.refresh)}"><ha-icon icon="mdi:refresh"></ha-icon></button>`
          : '') +
        this._detailButton(t) +
        '</div>';
      header.querySelector('.refresh-btn')?.addEventListener('click', this._refresh.bind(this));
      header.querySelector('.detail')?.addEventListener('click', this._toggleDetail.bind(this));
    }
    if (hero) {
      header.classList.toggle('night', socialNight(this._hass, c));
      header.classList.toggle('bare', c.illustration_background === false);
    }
    var locale = this._locale();
    var featured = compact ? this._featured(m) : null;
    var status = compact ? (featured ? featured.status : 'unknown') : m.status;
    var anyData = compact ? !!featured?.available : m.total !== null;
    header.setAttribute('data-scene', !anyData ? 'idle' : status === 'unknown' ? 'flat' : status);
    header.style.setProperty('--sc-state', status === 'unknown' ? 'var(--sc-accent)' : socialStatusColor(status));
    var logo = header.querySelector('.logo');
    var logoHtml = compact && featured
      ? `<span class="brand" style="--c:${socialEsc(featured.color)}">${socialGlyph(featured.platform)}</span>`
      : `<ha-icon icon="${SOCIAL_ICON}"></ha-icon>`;
    if (logo.__html !== logoHtml) {
      logo.__html = logoHtml;
      logo.innerHTML = logoHtml;
    }
    logo.classList.toggle('is-brand', !!(compact && featured));
    var name = header.querySelector('.name');
    var count = header.querySelector('.count');
    var chip = header.querySelector('.chip.st');
    var periodTxt = this._periodLabel(t, this._period);
    if (compact) {
      // The account's name, then its followers and their change: the banner keeps the room for the scene.
      name.textContent = featured ? featured.name : c.title || t.default_title;
      count.textContent = !featured
        ? t.no_entity
        : !featured.available
          ? socialFmt(t.unavailable, { name: featured.name })
          : [socialCompact(featured.value, locale), featured.delta === null ? '' : `${socialSigned(featured.delta, locale, true)} · ${periodTxt}`]
              .filter(Boolean)
              .join(' · ');
    } else {
      name.textContent = c.title || t.default_title;
      var n = m.accounts.length;
      count.textContent = m.total === null
        ? (n ? t.unavailable_all : t.no_entity)
        : `${socialCompact(m.total, locale)} ${t.followers}` + (m.delta !== null ? ` · ${socialSigned(m.delta, locale, true)} · ${periodTxt}` : '');
    }
    chip.hidden = !anyData;
    chip.style.setProperty('--c', status === 'unknown' ? 'var(--disabled-text-color, #9e9e9e)' : socialStatusColor(status));
    // Without history (recorder unreachable, sensor excluded from it) the change can never be known: say so.
    var label = status === 'unknown' && this._historyError ? t.history_off : t[`status_${status}`] || '';
    chip.querySelector('.txt').textContent = label;
    chip.title = label;
    var err = header.querySelector('.sub.error');
    err.hidden = !this._refreshError;
    err.textContent = this._refreshError || '';
    count.hidden = !!this._refreshError;
    header.querySelector('.refresh-btn')?.classList.toggle('spinning', !!this._refreshing);
    this._fitPill();
  }

  // A pill on a line of its own leaves it for a moment to be measured: the card keeps the height it had before the
  // drawing meanwhile, or a page scrolled to its end would move up.
  _fitPill() {
    if (typeof requestAnimationFrame !== 'function') return;
    cancelAnimationFrame(this._fitFrame);
    this._fitFrame = requestAnimationFrame(() => {
      this.style.minHeight = `${this._fitHeight || 0}px`;
      this._measurePill();
      this.style.minHeight = '';
      this._fitHeight = this.offsetHeight;
    });
  }

  // The status pill stays right after the title while the whole title fits beside it; otherwise it takes a line of
  // its own under the subtitle. Measured after layout, so that it holds in every language and width.
  _measurePill() {
    var titles = this._root?.querySelector('.titles');
    var name = titles?.querySelector('.name');
    if (!titles || !name || !titles.classList) return;
    titles.classList.remove('below');
    if (socialTextWidth(name) > name.getBoundingClientRect().width + 0.05) titles.classList.add('below');
  }

  // The mini card's account: the configured entity, else the first one with a count.
  _featured(m) {
    return m.accounts.find((a) => a.entity === this._config.entity) || m.accounts.find((a) => a.available) || m.accounts[0] || null;
  }

  _detailButton() {
    return '';
  }

  _metricText(t, a, locale) {
    if (a.metric === 'none' || a.secondary === null) return '';
    return `${socialCompact(a.secondary, locale)} ${t[`metric_${a.metric}`] || a.metric}`;
  }

  _renderBody(t, m) {
    var body = this._root.querySelector('.body');
    if (this._compact()) {
      socialMorph(body, '');
      return;
    }
    if (!m.accounts.length) {
      socialMorph(body, `<div class="empty">${socialEsc(t.no_entity)}</div>`);
      return;
    }
    var locale = this._locale();
    var c = this._config;
    var deltaCls = m.delta === null ? 'none' : m.delta > 0 ? 'up' : m.delta < 0 ? 'down' : 'flat';
    var deltaTxt = m.delta === null
      ? (m.total !== null && (this._history || this._historyError) ? t.no_history : '')
      : [socialSigned(m.delta, locale), socialPercent(m.delta, m.base, locale)].filter(Boolean).join(' · ');
    var segs = SOCIAL_PERIODS.map((p) =>
      `<button class="seg-b" role="tab" data-period="${p}" aria-selected="${p === this._period}">${socialEsc(this._periodLabel(t, p))}</button>`,
    ).join('');
    var head =
      '<div class="total">' +
      `<div class="big"><span class="num">${socialEsc(socialCompact(m.total, locale))}</span>` +
      `<span class="delta d-${deltaCls}">${socialEsc(deltaTxt)}</span></div>` +
      `<div class="seg" role="tablist" aria-label="${socialEsc(t.period)}">${segs}</div></div>`;
    var tiles = m.accounts.map((a, i) => this._tileHtml(t, a, i, locale, c)).join('');
    socialMorph(body, `${head}<div class="tiles">${tiles}</div>`);
  }

  _tileHtml(t, a, i, locale, c) {
    var st = a.status;
    var color = socialStatusColor(st);
    var badge = !a.available
      ? t.unavailable_short
      : a.delta === null
        ? '—'
        : a.delta === 0
          ? t.stable
          : `${a.delta > 0 ? '↑' : '↓'} ${socialSigned(a.delta, locale, true)}`;
    var l2 = !a.available ? socialFmt(t.unavailable, { name: a.name }) : this._metricText(t, a, locale) || a.network || a.username;
    var goal = '';
    if (c.show_goal !== false && a.available && a.goal) {
      var pct = Math.max(0, Math.min(100, Math.floor((a.value / a.goal) * 100)));
      goal =
        `<div class="goal"><span>${socialEsc(socialFmt(t.goal, { goal: socialCompact(a.goal, locale) }))}</span><span>${pct} %</span></div>` +
        `<div class="bar"><i style="width:${pct}%"></i></div>`;
    }
    var path = a.stats ? socialPath(a.stats.series, 100, 18, 2) : null;
    var spark = path
      ? `<svg class="spark" viewBox="0 0 100 18" preserveAspectRatio="none" aria-hidden="true"><path class="area" d="${path} L100,18 L0,18 Z"/>` +
        `<path class="line" d="${path}"/></svg>`
      : '<div class="spark-gap"></div>';
    // The network first: several accounts often share one name.
    var label = `${[a.network, a.name].filter(Boolean).join(' · ')}, ${a.available ? socialFull(a.value, locale) : t.unavailable_short}`;
    return `<div class="tile s-${st}${a.available ? '' : ' off'}" role="button" tabindex="0" data-i="${i}" data-entity="${socialEsc(a.entity)}" aria-label="${socialEsc(label)}"` +
      ` style="--c:${socialEsc(a.color)};--st:${color}">` +
      `<span class="badge">${socialEsc(badge)}</span>` +
      `<div class="row"><span class="pill">${socialGlyph(a.platform)}<span class="dot"></span></span>` +
      `<div class="main"><div class="l1"><span class="nm">${socialEsc(a.name)}</span>` +
      `<span class="val">${socialEsc(socialCompact(a.value, locale))}</span></div>` +
      `<div class="l2">${socialEsc(l2)}</div></div></div>${goal}${spark}</div>`;
  }

  _onBodyClick(ev) {
    var seg = ev.target.closest?.('[data-period]');
    if (seg) {
      ev.stopPropagation();
      this._period = seg.getAttribute('data-period');
      this._render();
      return;
    }
    var tile = ev.target.closest?.('.tile');
    if (!tile) return;
    ev.stopPropagation();
    // The popup follows its account, not its place: the list may change while it is open.
    var id = tile.getAttribute('data-entity');
    this._open = this._open === id ? null : id;
    this._render();
    if (this._open !== null) this._root.querySelector('.popup .close')?.focus?.({ preventScroll: true });
  }

  _onBodyKeydown(ev) {
    if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.classList?.contains('tile')) {
      ev.preventDefault();
      this._onBodyClick(ev);
    }
  }

  _renderPopup(t, m) {
    var popup = this._root.querySelector('.popup');
    var a = this._open === null || this._open === undefined || this._compact() ? null : m.accounts.find((x) => x.entity === this._open) || null;
    popup.hidden = !a;
    if (!a) {
      socialMorph(popup, '');
      return;
    }
    var locale = this._locale();
    var path = a.stats ? socialPath(a.stats.series, 300, 70, 4) : null;
    var chart = path
      ? `<svg class="chart" viewBox="0 0 300 70" preserveAspectRatio="none" aria-hidden="true"><path class="grid" d="M0,23 H300 M0,47 H300"/>` +
        `<path class="area" d="${path} L300,70 L0,70 Z"/><path class="line" d="${path}"/></svg>`
      : `<div class="chart empty">${socialEsc(t.no_history)}</div>`;
    var bestTxt = a.best
      ? `${socialSigned(a.best.gain, locale)} · ${new Date(a.best.t).toLocaleDateString(locale, { day: 'numeric', month: 'short' })}`
      : '—';
    var perDay = a.perDay === null ? '—' : socialSigned(Math.round(a.perDay), locale);
    var goalTxt = !a.goal ? '—' : a.value >= a.goal ? t.goal_reached : a.eta ? socialFmt(t.eta_days, { n: a.eta }) : '—';
    var cell = (k, v) => `<div class="cell"><div class="k">${socialEsc(k)}</div><div class="v">${socialEsc(v)}</div></div>`;
    var url = socialSafeUrl(a.url);
    socialMorph(
      popup,
      `<div class="p-head" style="--c:${socialEsc(a.color)}"><span class="pill">${socialGlyph(a.platform)}</span>` +
        `<div class="p-titles"><div class="p-name">${socialEsc(a.name)}</div>` +
        `<div class="p-sub">${socialEsc([`${socialFull(a.value, locale)} ${t.followers}`, a.username].filter(Boolean).join(' · '))}</div></div>` +
        `<button class="hbtn close" aria-label="${socialEsc(t.close)}" title="${socialEsc(t.close)}"><ha-icon icon="mdi:close"></ha-icon></button></div>` +
        `<div class="p-period">${socialEsc(this._periodLabel(t, this._period))}` +
        (a.delta !== null ? ` · <span class="d-${a.delta > 0 ? 'up' : a.delta < 0 ? 'down' : 'flat'}">${socialEsc(socialSigned(a.delta, locale))}</span>` : '') +
        `</div><div style="--c:${socialEsc(a.color)}">${chart}</div>` +
        `<div class="cells">${cell(t.avg_day, perDay)}${cell(t.best_day, bestTxt)}${cell(socialFmt(t.goal, { goal: socialCompact(a.goal, locale) }), goalTxt)}</div>` +
        (url ? `<a class="open" href="${socialEsc(url)}" target="_blank" rel="noopener noreferrer"><ha-icon icon="mdi:open-in-new"></ha-icon>${socialEsc(t.open_profile)}</a>` : ''),
    );
  }

  _toggleDetail() {}

  _refresh(ev) {
    ev?.stopPropagation?.();
    if (this._refreshing) return;
    var ids = [...new Set(this._accounts().map((a) => this._hass.states[a.entity]?.attributes?.config_entry_id).filter(Boolean))];
    this._refreshing = true;
    this._refreshError = '';
    this._render();
    Promise.resolve(this._hass.callService('social_stats', 'refresh', ids.length ? { config_entry_id: ids } : {}))
      .then(() => {
        this._refreshing = false;
        // New counts: the history is read again, so that the change follows.
        this._historyAt = 0;
        if (this._visible) this._loadHistory();
        this._render();
      })
      .catch((err) =>
        socialErrorText(this._hass, err).then((text) => {
          this._refreshing = false;
          this._refreshError = `${this._t().refresh_failed} ${text}`;
          this._render();
        }),
      );
  }

  static _styles() {
    return [
      `:host { display: block; --sc-accent: ${SOCIAL_ACCENT}; }`,
      // A 0 px high line gives the host a preferred width of 320 px but no minimum, so a `1fr 1fr` grid can shrink it.
      ':host::before { content: ""; display: grid; grid-template-columns: minmax(0, 320px); height: 0; }',
      'ha-card { position: relative; padding: 0 0 4px; overflow: hidden; container-type: inline-size; container-name: sc-card; }',
      // ── Header. Classic (illustration: false): the round icon, the title and its subtitle, the buttons.
      '.header { position: relative; display: flex; align-items: center; gap: 10px; padding: 12px 10px 8px 12px; min-height: 40px; }',
      '.head { flex: 1 1 0; min-width: 0; display: flex; align-items: center; gap: 10px; }',
      '.logo { width: 40px; height: 40px; flex: none; border-radius: 50%; display: grid; place-items: center;' +
        ' color: var(--sc-state, var(--sc-accent)); background: color-mix(in srgb, var(--sc-state, var(--sc-accent)) 16%, transparent); }',
      '.logo ha-icon { --mdc-icon-size: 24px; } .logo .glyph { width: 22px; height: 22px; }',
      '.logo.is-brand { color: var(--sc-brand, currentColor); } .logo .brand { display: grid; place-items: center; color: var(--c); }',
      '.titles { flex: 1 1 0; min-width: 0; overflow: hidden; display: flex; flex-direction: column; }',
      '.trow { display: flex; align-items: center; gap: 8px; min-width: 0; }',
      '.trow > .name { flex: 0 1 auto; min-width: 4ch; }',
      '.chip.st { flex: none; display: inline-flex; align-items: center; gap: 4px; padding: 1px 8px; border-radius: 12px; box-sizing: border-box;' +
        ' overflow: hidden; white-space: nowrap; font-size: 11px; font-weight: 500; line-height: 16px;' +
        ' color: color-mix(in srgb, var(--c) 45%, var(--primary-text-color)); background: color-mix(in srgb, var(--c) 15%, transparent); }',
      '.chip.st .dot { width: 7px; height: 7px; flex: none; border-radius: 50%; background: var(--c); }',
      '.chip[hidden], .sub[hidden], .popup[hidden] { display: none; }',
      '.below > .trow { display: contents; } .below .chip.st { order: 3; align-self: flex-start; margin-top: 3px; }',
      '@container sc-card (max-width: 260px) { .chip.st { padding: 0; width: 16px; height: 16px; justify-content: center; } .chip.st .txt { display: none; } }',
      ':host([hide-title]) .titles .name { display: none; }',
      '.name { font-size: 16px; font-weight: 500; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }',
      '.header:not(.hero) .name { color: var(--primary-text-color); }',
      '.sub { font-size: 12px; line-height: 16px; color: var(--sky-muted, var(--secondary-text-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }',
      '.sub.error { color: color-mix(in srgb, var(--error-color, #db4437) 55%, var(--sky-text, var(--primary-text-color))); }',
      '.buttons { display: flex; align-items: center; gap: 4px; flex: none; }',
      '.buttons:empty { display: none; }',
      '.hbtn, .detail { all: unset; box-sizing: border-box; flex: none; cursor: pointer; width: 26px; height: 26px; border-radius: 50%;' +
        ' display: grid; place-items: center; color: var(--secondary-text-color); --mdc-icon-size: 16px; }',
      '.hbtn:hover, .detail:hover { background: color-mix(in srgb, var(--secondary-text-color) 14%, transparent); color: var(--primary-text-color); }',
      '.hbtn:focus-visible, .detail:focus-visible, .tile:focus-visible, .seg-b:focus-visible, .open:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }',
      '.refresh-btn.spinning ha-icon { animation: social-spin 1s linear infinite; }',
      '@keyframes social-spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }',
      // ── Illustrated header: the sky, the creator's corner on the right, the floor, the texts laid on the sky.
      '.header.hero { display: block; padding: 0; height: var(--hero-h); overflow: hidden; --hero-h: 90px; --road-h: 10px; --scene-max: 56%;' +
        ' --scene-w: min(calc((var(--hero-h) - var(--road-h) + 5px) * 2.5), var(--scene-max));' +
        ' --sky-text: #0d2a45; --sky-muted: #3b5b78; color: var(--sky-text);' +
        ' background: linear-gradient(90deg, #f6f1ff 0%, #ece4fd 34%, #d9ccfa 70%, #c9b8f6 100%); }',
      '.header.hero.night { --sky-text: #ffffff; --sky-muted: rgba(255,255,255,.78);' +
        ' background: linear-gradient(90deg, #22193f 0%, #1c1538 36%, #161030 72%, #110c27 100%); }',
      '.hero .scene { position: absolute; z-index: 1; right: 0; bottom: calc(var(--road-h) - 5px); height: calc(100% - var(--road-h) + 5px); width: var(--scene-w); }',
      // The floor: wooden boards, the same thickness as the roads and tracks of the other cards.
      '.hero .floor { position: absolute; left: 0; right: 0; bottom: 0; height: var(--road-h); background: #c79a6c; box-shadow: inset 0 1px 0 #a87b4f;' +
        ' background-image: repeating-linear-gradient(90deg, transparent 0 46px, rgba(110,70,35,.35) 46px 47px); }',
      '.hero.night .floor { background-color: #4a3524; box-shadow: inset 0 1px 0 #382718; background-image: repeating-linear-gradient(90deg, transparent 0 46px, rgba(0,0,0,.3) 46px 47px); }',
      '.hero .head { position: absolute; z-index: 2; left: 0; top: 0; bottom: var(--road-h); right: var(--scene-w); box-sizing: border-box; padding: 8px 8px 8px 14px; }',
      '.hero .logo { background: rgba(255,255,255,.62); box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--sc-state, var(--sc-accent)) 22%, transparent); }',
      '.hero.night .logo { background: rgba(255,255,255,.12); color: color-mix(in srgb, var(--sc-state, var(--sc-accent)) 78%, #ffffff); box-shadow: inset 0 0 0 1px rgba(255,255,255,.14); }',
      '.hero.night .logo .brand { color: color-mix(in srgb, var(--c) 70%, #ffffff); }',
      '.hero .buttons { position: absolute; z-index: 3; top: 5px; right: 5px; }',
      '.hero .hbtn, .hero .detail { width: 24px; height: 24px; color: #3b3360; background: rgba(255,255,255,.55); box-shadow: inset 0 0 0 1px rgba(255,255,255,.7);' +
        ' -webkit-backdrop-filter: blur(4px); backdrop-filter: blur(4px); }',
      '.hero.night .hbtn, .hero.night .detail { color: #ffffff; background: rgba(255,255,255,.12); box-shadow: inset 0 0 0 1px rgba(255,255,255,.2); }',
      '.hero .hbtn:hover, .hero .detail:hover { background: rgba(255,255,255,.75); } .hero.night .hbtn:hover, .hero.night .detail:hover { background: rgba(255,255,255,.22); }',
      '.hero .chip.st { color: color-mix(in srgb, var(--c) 45%, #0d2a45); background: color-mix(in srgb, var(--c) 18%, rgba(255,255,255,.78)); }',
      '.hero.night .chip.st { color: color-mix(in srgb, var(--c) 35%, #ffffff); background: color-mix(in srgb, var(--c) 30%, rgba(8,18,38,.55)); }',
      // Scenery colours, day and night.
      '.scene .sun { fill: #ffd65a; } .scene .moon, .scene .stars { display: none; fill: #f3eed2; }',
      '.night .scene .sun { display: none; } .night .scene .moon, .night .scene .stars { display: inline; } .scene .stars { fill: #ffffff; }',
      '.scene .clouds { fill: #ffffff; opacity: .92; } .night .scene .clouds { opacity: .1; }',
      '.scene .hill { fill: #b9a3ee; } .night .scene .hill { fill: #2c2257; }',
      '.scene .glow { fill: #fff3c4; opacity: .55; } .night .scene .glow { opacity: .35; }',
      '.scene .ring { fill: none; stroke: #fff7d6; stroke-width: 3; } .scene .pole, .scene .legs { fill: none; stroke: #4b4a63; stroke-width: 1.2; stroke-linecap: round; stroke-linejoin: round; }',
      '.night .scene .pole, .night .scene .legs { stroke: #9a95c4; }',
      '.scene .mount { fill: #4b4a63; } .night .scene .mount { fill: #9a95c4; }',
      '.scene .case { fill: #2c2a3d; } .scene .screen { fill: #b8d8f4; } .night .scene .screen { fill: #6f8fd6; }',
      '.scene .play { fill: #ffffff; } .scene .rec { fill: #e53935; }',
      '.scene .leaf { fill: #5bb36a; } .scene .l2 { fill: #77c785; } .night .scene .leaf { fill: #2f6f3e; } .night .scene .l2 { fill: #3d8550; }',
      '.scene .pot { fill: #e0835b; } .night .scene .pot { fill: #9b5236; }',
      `.scene .heart { fill: #ec407a; } .scene .heart.pale { fill: #f48fb1; } .scene .heart.grey { fill: #9e9e9e; }`,
      '.scene .plus { fill: #ffffff; stroke: #378add; stroke-width: .7; } .scene .plus-t { font: 700 3.6px sans-serif; fill: #185fa5; }',
      '.scene .playb { fill: #e53935; } .scene .playt { fill: #ffffff; }',
      // What each scene shows: the rising bubbles (up), the falling hearts (down), the phone off (idle).
      '.scene .rise, .scene .fall { display: none; } [data-scene="up"] .scene .rise, [data-scene="down"] .scene .fall { display: inline; }',
      '[data-scene="idle"] .scene .screen { fill: #3a3850; } [data-scene="idle"] .scene .play, [data-scene="idle"] .scene .rec, [data-scene="idle"] .scene .glow { display: none; }',
      '[data-scene="idle"] .scene .ring { stroke: #cfcbe0; } .night[data-scene="idle"] .scene .ring { stroke: #5a5680; }',
      '[data-scene="down"] .scene .glow { opacity: .25; }',
      // ── Animations, each 8 s or a divisor of it, so a recording of 8 s loops.
      '.scene .b { transform-box: fill-box; transform-origin: center; }',
      '.scene .rise .b { opacity: 0; animation: social-rise 4s ease-out infinite; }',
      '.scene .rise .b2 { animation-delay: -1s; } .scene .rise .b3 { animation-delay: -2s; } .scene .rise .b4 { animation-delay: -3s; }',
      '.scene .fall .b { opacity: 0; animation: social-fall 4s ease-in infinite; } .scene .fall .b3 { animation-delay: -2s; }',
      '.scene .rec { animation: social-blink 1s steps(2) infinite; }',
      '.scene .glow { transform-box: fill-box; transform-origin: center; animation: social-glow 4s ease-in-out infinite; }',
      '.scene .cloud { animation: social-drift 4s ease-in-out infinite alternate; } .scene .cloud.c2 { animation-delay: -2s; animation-direction: alternate-reverse; }',
      '.scene .stars .tw { animation: social-twinkle 4s ease-in-out infinite; }',
      '[data-scene="up"] .scene .phone { animation: social-buzz 2s ease-in-out infinite; transform-box: fill-box; transform-origin: bottom center; }',
      '@keyframes social-rise { 0% { transform: translate(0, 10px) scale(.5); opacity: 0; } 15% { opacity: 1; } 80% { opacity: 1; } 100% { transform: translate(0, -24px) scale(1); opacity: 0; } }',
      '@keyframes social-fall { 0% { transform: translate(0, 0); opacity: 0; } 15% { opacity: 1; } 85% { opacity: .9; } 100% { transform: translate(-2px, 32px) rotate(25deg); opacity: 0; } }',
      '@keyframes social-blink { 0%, 100% { opacity: 1; } 50% { opacity: .15; } }',
      '@keyframes social-glow { 0%, 100% { transform: scale(.92); } 50% { transform: scale(1.06); } }',
      '@keyframes social-drift { from { transform: translateX(-7px); } to { transform: translateX(7px); } }',
      '@keyframes social-twinkle { 0%, 100% { opacity: 1; } 50% { opacity: .3; } }',
      '@keyframes social-buzz { 0%, 70%, 100% { transform: rotate(0); } 76% { transform: rotate(-2deg); } 82% { transform: rotate(2deg); } 88% { transform: rotate(-1deg); } }',
      // Without background: the corner stands on a hairline of the card, the texts take the card's look.
      '.header.hero.bare, .header.hero.bare.night { background: none; --sky-text: var(--primary-text-color); --sky-muted: var(--secondary-text-color); }',
      '.bare .scene .sun, .bare .scene .moon, .bare .scene .stars, .bare .scene .clouds, .bare .scene .hill { display: none; }',
      '.hero.bare .floor, .hero.bare.night .floor { background: none; box-shadow: inset 0 -1px 0 var(--divider-color, rgba(127,127,127,.25)); }',
      '.hero.bare .logo, .hero.bare.night .logo { color: var(--sc-state, var(--sc-accent)); background: color-mix(in srgb, var(--sc-state, var(--sc-accent)) 16%, transparent); box-shadow: none; }',
      '.hero.bare .hbtn, .hero.bare .detail { color: var(--secondary-text-color); background: none; box-shadow: none; }',
      // Narrow card: no scene, the texts take the width up to the corner buttons.
      '.hero { --btns-w: 34px; } .hero:has(.buttons > :nth-child(2)) { --btns-w: 62px; }',
      '@container sc-card (max-width: 300px) { ha-card:not(.mini) .hero .scene { display: none; } ha-card:not(.mini) .hero .head { right: 0; padding-right: var(--btns-w); } }',
      // ── Body: the total, its change and the period, then the tiles.
      '.body { padding: 10px 10px 6px; display: flex; flex-direction: column; gap: 8px; }',
      '.body:empty { display: none; }',
      '.empty { padding: 4px; font-size: 13px; color: var(--secondary-text-color); }',
      '.total { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; padding: 0 2px; }',
      '.big { display: flex; align-items: baseline; gap: 8px; min-width: 0; }',
      '.num { font-size: 26px; font-weight: 500; line-height: 1.1; color: var(--primary-text-color); }',
      '.delta { font-size: 12.5px; color: var(--secondary-text-color); white-space: nowrap; }',
      '.d-up { color: color-mix(in srgb, var(--success-color, #43a047) 75%, var(--primary-text-color)); }',
      '.d-down { color: color-mix(in srgb, var(--error-color, #db4437) 75%, var(--primary-text-color)); }',
      '.seg { display: inline-flex; gap: 2px; padding: 2px; border-radius: 999px; box-shadow: inset 0 0 0 1px var(--divider-color, rgba(127,127,127,.25)); }',
      '.seg-b { all: unset; cursor: pointer; font-size: 11.5px; line-height: 18px; padding: 1px 9px; border-radius: 999px; color: var(--secondary-text-color); }',
      '.seg-b:hover { color: var(--primary-text-color); }',
      // The period picked: an accent outline on a see-through face (ha-* charter: no filled button).
      '.seg-b[aria-selected="true"] { color: color-mix(in srgb, var(--primary-color) 40%, var(--primary-text-color)); background: transparent; box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--primary-color) 60%, transparent); }',
      '.tiles { display: flex; flex-direction: column; gap: 6px; }',
      // The tiles of the cards: neutral background, tinted round icon with its state badge, the name in bold and a
      // coloured state line, a 10 px radius.
      '.tile { position: relative; cursor: pointer; border-radius: 10px; padding: 9px 10px 0; overflow: hidden; outline: none;' +
        ' background: var(--secondary-background-color, rgba(127,127,127,.1)); transition: background .2s; }',
      '.tile:hover { background: color-mix(in srgb, var(--c) 10%, var(--secondary-background-color, transparent)); }',
      '.tile .badge { position: absolute; top: 9px; right: 9px; font-size: 11px; font-weight: 500; line-height: 16px; padding: 0 7px; border-radius: 999px; white-space: nowrap;' +
        ' color: color-mix(in srgb, var(--st) 55%, var(--primary-text-color)); background: color-mix(in srgb, var(--st) 15%, transparent); }',
      '.s-flat .badge, .s-unknown .badge { color: var(--secondary-text-color); background: none; box-shadow: inset 0 0 0 1px var(--divider-color, rgba(127,127,127,.3)); }',
      '.row { display: flex; align-items: center; gap: 10px; padding-right: 74px; }',
      '.pill { position: relative; flex: none; width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center;' +
        ' color: var(--c); background: color-mix(in srgb, var(--c) 16%, transparent); }',
      '.pill .glyph { width: 22px; height: 22px; }',
      '.pill .dot { position: absolute; right: -1px; bottom: -1px; width: 10px; height: 10px; border-radius: 50%; background: var(--st);' +
        ' box-shadow: 0 0 0 2px var(--secondary-background-color, var(--card-background-color, #fff)); }',
      '.s-up .pill .dot { animation: social-ping 2s ease-out infinite; }',
      '.main { flex: 1; min-width: 0; }',
      '.l1 { display: flex; align-items: baseline; gap: 6px; min-width: 0; }',
      '.nm { min-width: 0; font-size: 14px; font-weight: 500; line-height: 1.3; color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }',
      '.val { flex: none; font-size: 13px; color: var(--secondary-text-color); }',
      '.l2 { font-size: 12px; line-height: 1.3; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }',
      '.off .nm { color: var(--secondary-text-color); }',
      '.goal { display: flex; justify-content: space-between; font-size: 11px; color: var(--secondary-text-color); margin-top: 8px; }',
      '.bar { height: 3px; border-radius: 2px; margin-top: 3px; background: color-mix(in srgb, var(--secondary-text-color) 18%, transparent); overflow: hidden; }',
      '.bar i { display: block; height: 100%; border-radius: 2px; background: var(--c); }',
      '.spark { display: block; width: calc(100% + 20px); height: 18px; margin: 6px -10px 0; }',
      '.spark .area { fill: var(--c); opacity: .14; } .spark .line { fill: none; stroke: var(--c); stroke-width: 1.3; opacity: .65; vector-effect: non-scaling-stroke; }',
      '.spark-gap { height: 9px; }',
      '@keyframes social-ping { 0% { box-shadow: 0 0 0 2px var(--secondary-background-color, #fff), 0 0 0 2px color-mix(in srgb, var(--st) 60%, transparent); }' +
        ' 70%, 100% { box-shadow: 0 0 0 2px var(--secondary-background-color, #fff), 0 0 0 7px transparent; } }',
      // ── Detail popup, at the top of the card (like the popups of the other cards), closed by a click elsewhere.
      '.popup { position: absolute; z-index: 5; left: 8px; right: 8px; top: 8px; box-sizing: border-box; padding: 12px; border-radius: 12px;' +
        ' background: var(--card-background-color, #fff); color: var(--primary-text-color);' +
        ' box-shadow: 0 8px 24px rgba(0,0,0,.18), 0 0 0 1px var(--divider-color, rgba(127,127,127,.2)); }',
      '.p-head { display: flex; align-items: center; gap: 10px; }',
      '.p-titles { flex: 1; min-width: 0; } .p-name { font-size: 15px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }',
      '.p-sub, .p-period { font-size: 12px; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }',
      '.p-period { margin-top: 10px; }',
      '.close { box-shadow: inset 0 0 0 1px var(--divider-color, rgba(127,127,127,.3)); }',
      '.chart { display: block; width: 100%; height: 70px; margin: 4px 0 8px; }',
      '.chart .grid { stroke: var(--divider-color, rgba(127,127,127,.25)); stroke-dasharray: 3 3; vector-effect: non-scaling-stroke; }',
      '.chart .area { fill: var(--c); opacity: .14; } .chart .line { fill: none; stroke: var(--c); stroke-width: 2; vector-effect: non-scaling-stroke; }',
      '.chart.empty { height: auto; padding: 18px 0; text-align: center; font-size: 12px; color: var(--secondary-text-color); }',
      '.cells { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }',
      '.cell { border-radius: 10px; padding: 7px 8px; background: var(--secondary-background-color, rgba(127,127,127,.1)); min-width: 0; }',
      '.cell .k { font-size: 10.5px; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }',
      '.cell .v { font-size: 12.5px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }',
      // The popup's main action (ha-* charter): an accent outline on a see-through face, the icon in the accent color;
      // the padding is 1 px less for the border, so the button keeps its size.
      '.open { display: inline-flex; align-items: center; gap: 6px; margin-top: 10px; padding: 4px 11px; box-sizing: border-box; border-radius: 18px; font-size: 13px; font-weight: 500;' +
        ' text-decoration: none; background: transparent; border: 1px solid color-mix(in srgb, var(--primary-color) 60%, transparent);' +
        ' color: color-mix(in srgb, var(--primary-color) 40%, var(--primary-text-color)); --mdc-icon-size: 15px; }',
      '.open ha-icon { color: var(--primary-color); }',
      '.open:hover { background: color-mix(in srgb, var(--primary-color) 8%, transparent); border-color: color-mix(in srgb, var(--primary-color) 40%, transparent); }',
      // ── Mini card: a 240 px preferred width, the banner alone until its detail button unfolds the full card.
      ':host([mini])::before { grid-template-columns: minmax(0, 240px); }',
      'ha-card.mini { padding: 0; }',
      'ha-card:not(:has(> .body:not(:empty))) { padding-bottom: 0; }',
      'ha-card.mini .header.hero { --scene-max: 36%; }',
      'ha-card.mini .header:not(.hero) { padding-bottom: 12px; padding-right: 40px; }',
      '.header:not(.hero) .detail { position: absolute; top: 8px; right: 8px; box-shadow: inset 0 0 0 1px var(--divider-color, rgba(127,127,127,.3)); }',
      '@container sc-card (max-width: 280px) { ha-card.mini .hero .scene { display: none; } ha-card.mini .hero .head { right: 0; padding-right: var(--btns-w); } }',
      '@media (prefers-reduced-motion: reduce) { .scene *, .pill .dot, .refresh-btn.spinning ha-icon { animation: none !important; } .tile { transition: none; } }',
    ].join('\n');
  }
}
