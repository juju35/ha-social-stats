// ── social-card-editor ────────────────────────────────────────────────────────
// The visual editor of both cards. `accounts` (a list) stays YAML-only; the mini card's editor offers its account
// (`entity`) and the full card's options its unfolded view uses.
import { SOCIAL_CARD_VERSION, pickerDefine } from "./card-picker.js";
import { SOCIAL_DEFAULTS, SOCIAL_METRICS, SOCIAL_PERIODS } from "./i18n-helpers.js";
import { socialLang } from "./helpers.js";
import { SocialCard } from "./social-card.js";
import { SocialMiniCard } from "./social-mini-card.js";
import { SocialI18n } from "./i18n/social-i18n.js";

export var SOCIAL_LANGUAGES = [
  ['en', 'English'], ['fr', 'Français'], ['de', 'Deutsch'], ['es', 'Español'], ['sr', 'Српски'], ['sr-Latn', 'Srpski (latinica)'],
  ['it', 'Italiano'], ['nl', 'Nederlands'], ['pt', 'Português (Portugal)'], ['pl', 'Polski'], ['ro', 'Română'], ['da', 'Dansk'],
  ['sv', 'Svenska'], ['bg', 'Български'], ['ru', 'Русский'], ['uk', 'Українська'], ['hu', 'Magyar'], ['sk', 'Slovenčina'],
  ['cs', 'Čeština'], ['sl', 'Slovenščina'], ['lv', 'Latviešu'], ['el', 'Ελληνικά'],
];

export function socialEditorSchema(t, mini) {
  var options = (list, label) => list.map((v) => ({ value: v, label: label(v) }));
  return [
    ...(mini ? [{ name: 'entity', selector: { entity: { domain: 'sensor' } } }] : []),
    { name: 'title', selector: { text: {} } },
    { name: 'period', selector: { select: { mode: 'dropdown', options: options(SOCIAL_PERIODS, (p) => t[`period_${p}`] || p) } } },
    { name: 'secondary_metric', selector: { select: { mode: 'dropdown', options: options(SOCIAL_METRICS, (m) => t.editor[`metric_${m}`] || m) } } },
    {
      type: 'grid',
      name: '',
      schema: [
        { name: 'show_title', selector: { boolean: {} } },
        { name: 'show_refresh', selector: { boolean: {} } },
        { name: 'show_goal', selector: { boolean: {} } },
        { name: 'illustration', selector: { boolean: {} } },
        { name: 'animations', selector: { boolean: {} } },
        { name: 'illustration_background', selector: { boolean: {} } },
      ],
    },
    {
      name: 'illustration_theme',
      selector: {
        select: {
          mode: 'dropdown',
          options: [
            { value: 'auto', label: t.editor.theme_auto },
            { value: 'day', label: t.editor.theme_day },
            { value: 'night', label: t.editor.theme_night },
          ],
        },
      },
    },
    {
      name: 'language',
      selector: {
        select: { mode: 'dropdown', options: [{ value: '', label: t.editor.lang_auto }, ...SOCIAL_LANGUAGES.map(([v, l]) => ({ value: v, label: l }))] },
      },
    },
  ];
}

export class SocialCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = Object.assign({}, config);
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._form) this._form.hass = hass;
    else this._render();
  }

  _render() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement('ha-form');
      this._form.addEventListener('value-changed', this._valueChanged.bind(this));
      this.appendChild(this._form);
    }
    var mini = String(this._config.type || '').endsWith('social-mini-card');
    // The labels follow the language picked in the editor. The schema carries translated option labels: it is set
    // again when they change too, e.g. once the language's translations have loaded after a first render in
    // English, with a new label function so that the field names are translated again as well.
    var lang = socialLang(this._hass, this._config);
    var t = SocialI18n[lang];
    var schema = socialEditorSchema(t, mini);
    var schemaKey = JSON.stringify([lang, mini, schema]);
    if (schemaKey !== this._schemaKey) {
      this._schemaKey = schemaKey;
      this._form.computeLabel = (field) => t.editor[field.name] || field.name;
      this._form.schema = schema;
    }
    this._form.hass = this._hass;
    // Show the defaults as set, so the toggles match what the card does.
    this._form.data = Object.assign({}, SOCIAL_DEFAULTS, this._config);
  }

  _valueChanged(ev) {
    var value = Object.assign({}, ev.detail.value);
    // Keep the YAML short: drop options left at their default.
    for (var key of Object.keys(SOCIAL_DEFAULTS)) {
      if (value[key] === SOCIAL_DEFAULTS[key]) delete value[key];
    }
    for (var empty of ['title', 'entity', 'language']) if (!value[empty]) delete value[empty];
    this._config = value;
    this.dispatchEvent(new CustomEvent('config-changed', { detail: { config: value }, bubbles: true, composed: true }));
  }
}

if (!customElements.get('social-card-editor')) {
  pickerDefine('social-card-editor', SocialCardEditor);
}

export var socialDefined = false;
if (!customElements.get('social-card')) {
  pickerDefine('social-card', SocialCard);
  socialDefined = true;
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: 'social-card',
    name: 'Social Stats',
    description: 'Followers of YouTube, Instagram and TikTok accounts under an animated creator corner: total, change over 24 h / 7 days / 30 days, goals and curves.',
    preview: true,
    documentationURL: 'https://github.com/juju35/ha-social-stats',
  });
}
if (!customElements.get('social-mini-card')) {
  pickerDefine('social-mini-card', SocialMiniCard);
  socialDefined = true;
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: 'social-mini-card',
    name: 'Social Stats mini',
    description: 'One account and its change on an animated banner, with a button to show the full card.',
    preview: true,
    documentationURL: 'https://github.com/juju35/ha-social-stats',
  });
}
if (socialDefined) {
  console.info(`%c SOCIAL-CARD %c v${SOCIAL_CARD_VERSION} `, 'color:#fff;background:#ea5f9f;font-weight:700', 'color:#ea5f9f;background:#fff');
}
