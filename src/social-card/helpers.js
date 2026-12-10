// ── Helpers shared by the cards: platforms, accounts, numbers, languages, DOM patching ───────────────────────
import { SOCIAL_DEFAULTS } from "./i18n-helpers.js";
import { SocialI18n } from "./i18n/social-i18n.js";

// The platforms the cards know: their colour (tints of the tiles) and a small glyph drawn in a 24 × 24 box, in
// currentColor. Any other platform gets the generic one.
export var SOCIAL_PLATFORMS = {
  youtube: {
    name: 'YouTube', color: '#e53935', metric: 'views',
    glyph: '<path fill-rule="evenodd" d="M4.5 5.5h15a2.5 2.5 0 0 1 2.5 2.5v8a2.5 2.5 0 0 1-2.5 2.5h-15A2.5 2.5 0 0 1 2 16V8a2.5 2.5 0 0 1 2.5-2.5zM10 8.6v6.8l5.6-3.4z"/>',
  },
  instagram: {
    name: 'Instagram', color: '#d6249f', metric: 'posts',
    glyph: '<rect x="3.2" y="3.2" width="17.6" height="17.6" rx="5" fill="none" stroke="currentColor" stroke-width="2.2"/>' +
      '<circle cx="12" cy="12" r="4.1" fill="none" stroke="currentColor" stroke-width="2.2"/><circle cx="17.3" cy="6.7" r="1.4"/>',
  },
  tiktok: {
    name: 'TikTok', color: '#ee1d52', metric: 'likes',
    glyph: '<path d="M13.2 3h3c.3 2.2 1.7 3.7 3.8 3.9v3.1c-1.5 0-2.8-.4-3.8-1.1v6.4a5.6 5.6 0 1 1-5.6-5.6c.3 0 .6 0 .9.1v3.2a2.5 2.5 0 1 0 1.7 2.3z"/>',
  },
  twitch: {
    name: 'Twitch', color: '#9146ff', metric: 'views',
    glyph: '<path fill-rule="evenodd" d="M5 3 3.5 6.5v12h4V21h2.5l2.5-2.5h3.5L21 13.5V3zm1.8 1.8h12.4v8l-2.6 2.6h-4l-2.5 2.5v-2.5H6.8zM11 7.5h1.8v4.5H11zm4.5 0h1.8v4.5h-1.8z"/>',
  },
  mastodon: {
    name: 'Mastodon', color: '#6364ff', metric: 'posts',
    glyph: '<path d="M12 3C7.4 3 4.4 4.4 4.4 8.6v4.6c0 4.4 2.8 6.8 7.4 6.9 1.6 0 3-.2 4.3-.6v-2c-1.4.4-2.9.6-4.3.5-1.6-.1-3.1-.6-3.3-2.4 1.3.3 2.8.5 4.2.5 4.8 0 6.9-1.6 6.9-5.6V8.6C19.6 4.4 16.6 3 12 3zm3.9 9.9h-2V9.2c0-.9-.4-1.3-1.1-1.3-.8 0-1.2.5-1.2 1.5v2h-1.9v-2c0-1-.4-1.5-1.2-1.5-.7 0-1.1.4-1.1 1.3v3.7h-2V9.1C5.4 7.2 6.4 6.2 8 6.2c.9 0 1.6.3 2 1l.5.8.5-.8c.4-.7 1.1-1 2-1 1.6 0 2.6 1 2.6 2.9z"/>',
  },
  other: {
    name: '', color: '#c2185b', metric: 'none',
    glyph: '<path d="M16 11a3 3 0 1 0-3-3 3 3 0 0 0 3 3zm-8 0a3 3 0 1 0-3-3 3 3 0 0 0 3 3zm0 2c-2.3 0-7 1.2-7 3.5V19h14v-2.5C15 14.2 10.3 13 8 13zm8 0c-.3 0-.6 0-1 .1a4.2 4.2 0 0 1 2 3.4V19h6v-2.5c0-2.3-4.7-3.5-7-3.5z"/>',
  },
};

// A text's whole width (px, fractional), cut or not: its text measured by a range, which neither the ellipsis nor the
// box clips — scrollWidth and clientWidth are whole pixels, so a text cut by less than one went unseen.
export function socialTextWidth(el) {
  var w = 0;
  try {
    var range = el.ownerDocument.createRange();
    range.selectNodeContents(el);
    w = range.getBoundingClientRect().width;
  } catch {
    // No range (an old engine): the box's measures below.
  }
  return Math.max(w, el.scrollWidth > el.clientWidth ? el.scrollWidth : el.getBoundingClientRect().width);
}

export function socialPlatform(key) {
  return SOCIAL_PLATFORMS[key] || SOCIAL_PLATFORMS.other;
}

export function socialGlyph(key, cls) {
  return `<svg class="${cls || 'glyph'}" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="currentColor">${socialPlatform(key).glyph}</svg>`;
}

// The platform of a sensor: the account's `platform`, the integration's attribute, else guessed from the entity id.
export function socialPlatformOf(acc, st) {
  if (acc?.platform) return String(acc.platform).toLowerCase();
  var attr = st?.attributes?.social_platform;
  if (attr) return attr;
  var id = String(acc?.entity || '');
  for (var key of Object.keys(SOCIAL_PLATFORMS)) if (key !== 'other' && id.includes(key)) return key;
  return 'other';
}

// The followers sensors of the Social Stats integration (they carry `social_platform`), in a stable order.
export function socialFindAccounts(hass) {
  if (!hass?.states) return [];
  return Object.keys(hass.states)
    .filter((id) => id.startsWith('sensor.') && hass.states[id].attributes?.social_platform)
    .sort((a, b) => {
      var pa = hass.states[a].attributes.social_platform, pb = hass.states[b].attributes.social_platform;
      var order = Object.keys(SOCIAL_PLATFORMS);
      return order.indexOf(pa) - order.indexOf(pb) || a.localeCompare(b);
    });
}

// The accounts a card shows: `accounts` (entities, or objects with entity / name / platform / goal / secondary),
// else `entity` alone, else every account of the integration.
export function socialAccountsOf(config, hass) {
  var list = Array.isArray(config?.accounts) && config.accounts.length
    ? config.accounts
    : config?.entity
      ? [config.entity]
      : socialFindAccounts(hass);
  return list
    .map((a) => (typeof a === 'string' ? { entity: a } : Object.assign({}, a)))
    .filter((a) => a && typeof a.entity === 'string' && a.entity);
}

// The number a state holds, or null.
export function socialNumber(state) {
  if (state == null || state === '' || state === 'unknown' || state === 'unavailable') return null;
  var n = Number(state);
  return Number.isFinite(n) ? n : null;
}

// Everything the cards draw for one account, read from its sensor.
export function socialReadAccount(acc, hass, config) {
  var st = hass?.states?.[acc.entity] || null;
  var platform = socialPlatformOf(acc, st);
  var meta = socialPlatform(platform);
  var attrs = st?.attributes || {};
  var metric = acc.secondary || config?.secondary_metric || SOCIAL_DEFAULTS.secondary_metric;
  if (metric === 'auto') metric = meta.metric;
  var secondary = null;
  if (metric !== 'none') {
    var other = acc.secondary_entity ? hass?.states?.[acc.secondary_entity] : null;
    secondary = other ? socialNumber(other.state) : socialNumber(attrs[metric]);
  }
  return {
    entity: acc.entity,
    platform: platform,
    color: acc.color || meta.color,
    name: acc.name || attrs.display_name || attrs.friendly_name || meta.name || acc.entity,
    network: meta.name || attrs.friendly_name || '',
    username: attrs.username || '',
    url: acc.url || attrs.url || '',
    value: st ? socialNumber(st.state) : null,
    available: !!st && socialNumber(st.state) !== null,
    found: !!st,
    stale: !!attrs.stale,
    integration: !!attrs.social_platform,
    goal: Number(acc.goal) > 0 ? Number(acc.goal) : null,
    metric: secondary === null ? 'none' : metric,
    secondary: secondary,
  };
}

// The next round figure above `value`: the goal shown when none is set.
export function socialAutoGoal(value) {
  var v = Math.max(0, Number(value) || 0);
  var steps = [[100, 10], [1000, 100], [10000, 1000], [50000, 5000], [100000, 10000], [500000, 50000], [1000000, 100000]];
  var step = 0;
  for (var s of steps) {
    if (v < s[0]) {
      step = s[1];
      break;
    }
  }
  if (!step) step = 10 ** (String(Math.floor(v)).length - 1) / 2;
  return (Math.floor(v / step) + 1) * step;
}

// The card's `language` option wins over the Home Assistant language. A full code the card knows (sr-Latn) is kept,
// otherwise its part before the dash, otherwise English.
export function socialLang(hass, config) {
  var lang = String(config?.language || (hass && (hass.locale?.language || hass.language)) || navigator.language || 'en');
  if (SocialI18n[lang]) return lang;
  lang = lang.split('-')[0];
  return SocialI18n[lang] ? lang : 'en';
}

// Locale for Intl: the full code of the card's language option, else of Home Assistant, when its base is the resolved
// language; plain "pt" is European Portuguese in Home Assistant but Brazilian in Intl.
export function socialLocale(hass, config) {
  var lang = socialLang(hass, config);
  var full = String(config?.language || (hass && (hass.locale?.language || hass.language)) || '');
  var sameScript = /-Latn\b/i.test(full) === /-Latn\b/i.test(lang);
  var locale = full && full.split('-')[0] === lang.split('-')[0] && sameScript ? full : lang;
  return locale === 'pt' ? 'pt-PT' : locale;
}

export function socialT(hass, config) {
  return SocialI18n[socialLang(hass, config)] || SocialI18n.en;
}

// 58 400 → "58.4K" (in the locale's own way): the compact figures of the header and the tiles.
export function socialCompact(n, locale) {
  if (n == null || !Number.isFinite(n)) return '—';
  try {
    return new Intl.NumberFormat(locale, { notation: 'compact', maximumFractionDigits: 1 }).format(n);
  } catch (e) {
    return String(Math.round(n));
  }
}

export function socialFull(n, locale) {
  if (n == null || !Number.isFinite(n)) return '—';
  try {
    return new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(n);
  } catch (e) {
    return String(Math.round(n));
  }
}

// A change with its sign: "+1,240", "−35", "0".
export function socialSigned(n, locale, compact) {
  if (n == null || !Number.isFinite(n)) return '';
  var abs = compact && Math.abs(n) >= 10000 ? socialCompact(Math.abs(n), locale) : socialFull(Math.abs(n), locale);
  return (n > 0 ? '+' : n < 0 ? '−' : '') + abs;
}

export function socialPercent(delta, base, locale) {
  if (!base || delta == null) return '';
  var p = (delta / base) * 100;
  try {
    var txt = new Intl.NumberFormat(locale, { maximumFractionDigits: 1, minimumFractionDigits: Math.abs(p) < 10 ? 1 : 0 }).format(Math.abs(p));
    return `${p > 0 ? '+' : p < 0 ? '−' : ''}${txt} %`;
  } catch (e) {
    return `${p.toFixed(1)} %`;
  }
}

export function socialEsc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
}

// Fills {name} placeholders.
export function socialFmt(text, values) {
  return String(text || '').replace(/\{(\w+)\}/g, (m, k) => (values && k in values ? values[k] : m));
}

// Only http(s) links are opened from the popup.
export function socialSafeUrl(url) {
  return /^https:\/\/[^\s"'<>]+$/i.test(String(url || '')) ? String(url) : '';
}

// ── DOM patching: a redraw updates the nodes already on the page instead of replacing them, so a state update never
// re-creates the scene nor restarts its animations, and the card keeps its height.
export function socialMorphAttrs(cur, next) {
  for (var a of Array.from(cur.attributes)) {
    if (!next.hasAttribute(a.name)) cur.removeAttribute(a.name);
  }
  for (var b of Array.from(next.attributes)) {
    if (cur.getAttribute(b.name) === b.value) continue;
    if (b.namespaceURI) cur.setAttributeNS(b.namespaceURI, b.name, b.value);
    else cur.setAttribute(b.name, b.value);
  }
}

// A Home Assistant element given no content (<ha-icon>) draws itself: kept while its attributes are the same.
export function socialMorphOwnDrawn(o, n) {
  if (!n.localName.includes('-') || n.firstChild) return false;
  var key = Array.from(n.attributes, (a) => `${a.name}=${a.value}`).join('\n');
  if (o.__morphKey === undefined && Array.from(n.attributes).every((a) => o.getAttribute(a.name) === a.value)) o.__morphKey = key;
  if (o.__morphKey !== key) {
    n.__morphKey = key;
    o.parentNode.replaceChild(n, o);
  }
  return true;
}

export function socialMorphChildren(cur, next) {
  var old = Array.from(cur.childNodes);
  var fresh = Array.from(next.childNodes);
  fresh.forEach((n, i) => {
    var o = old[i];
    var ref = cur.childNodes[i] || null;
    if (!o || o.nodeType !== n.nodeType || o.nodeName !== n.nodeName) {
      cur.insertBefore(n, ref);
      return;
    }
    if (o !== ref) cur.insertBefore(o, ref);
    if (n.nodeType !== 1) {
      if (o.nodeValue !== n.nodeValue) o.nodeValue = n.nodeValue;
    } else if (!socialMorphOwnDrawn(o, n)) {
      socialMorphAttrs(o, n);
      socialMorphChildren(o, n);
    }
  });
  while (cur.childNodes.length > fresh.length) cur.removeChild(cur.lastChild);
}

export function socialMorph(root, html) {
  var tpl = root.childNodes && typeof document !== 'undefined' && document.createElement?.('template');
  if (!tpl?.content) {
    root.innerHTML = html;
    return;
  }
  tpl.innerHTML = html;
  socialMorphChildren(root, tpl.content);
}

// A click inside Home Assistant's dialogs (more-info, confirmations) is not "outside" the card.
export function socialInDialog(ev) {
  return ev.composedPath().some((n) => ['ha-more-info-dialog', 'ha-dialog', 'dialog'].includes(n.localName));
}

// « A click elsewhere », caught on the pointer: iOS sends no click for a tap on something that is not clickable. It
// counts when the press and the release are both outside the card; keyboard clicks go through the click event.
export function socialWatchOutside(card, handler) {
  var downOutside = false;
  var outside = (ev) => !ev.composedPath().includes(card) && !socialInDialog(ev);
  var onDown = (ev) => {
    downOutside = outside(ev);
  };
  var onUp = (ev) => {
    if (downOutside && outside(ev)) handler(ev);
    downOutside = false;
  };
  var onClick = (ev) => {
    if (ev.detail === 0 && outside(ev)) handler(ev);
  };
  return {
    on() {
      document.addEventListener('pointerdown', onDown, true);
      document.addEventListener('pointerup', onUp, true);
      document.addEventListener('click', onClick, true);
    },
    off() {
      document.removeEventListener('pointerdown', onDown, true);
      document.removeEventListener('pointerup', onUp, true);
      document.removeEventListener('click', onClick, true);
    },
    // A tap (press and release at the same spot), for the tests.
    tap(ev) {
      onDown(ev);
      onUp(ev);
    },
  };
}

// Night illustration: forced by illustration_theme, else Home Assistant's dark theme alone.
export function socialNight(hass, config) {
  var mode = config?.illustration_theme;
  if (mode === 'night') return true;
  if (mode === 'day') return false;
  return !!hass?.themes?.darkMode;
}

// Service errors carry a translation key: shown in the user's language, else the message the backend sent.
export function socialErrorText(hass, err) {
  var fallback = String(err?.message || err || '').replace(/^Validation error: /, '');
  var key = err?.translation_key;
  if (!key || err.translation_domain !== 'social_stats' || typeof hass?.loadBackendTranslation !== 'function') {
    return Promise.resolve(fallback);
  }
  return Promise.resolve(hass.loadBackendTranslation('exceptions', 'social_stats'))
    .then((localize) => (localize || hass.localize)(`component.social_stats.exceptions.${key}.message`, err.translation_placeholders || {}) || fallback)
    .catch(() => fallback);
}
