// ── social-mini-card ──────────────────────────────────────────────────────────
// One account on the illustrated banner: its name and followers, its change over the period and the status pill. Its
// detail button (top right) unfolds the full card in place; a click outside the card folds it back.
import { socialEsc, socialInDialog, socialWatchOutside } from "./helpers.js";
import { SocialCard } from "./social-card.js";

export class SocialMiniCard extends SocialCard {
  constructor() {
    super();
    this._zoomed = false;
    this._onOutsideMini = (ev) => {
      if (this._zoomed && !ev.composedPath().includes(this) && !socialInDialog(ev)) this._setZoom(false);
    };
  }

  connectedCallback() {
    // Compact again before the base card draws it back.
    (this._miniWatch = this._miniWatch || socialWatchOutside(this, this._onOutsideMini)).on();
    super.connectedCallback();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    this._miniWatch?.off();
    this._zoomed = false;
  }

  setConfig(config) {
    // The host attribute behind the mini card's styles; never set in the constructor.
    this.setAttribute?.('mini', '');
    super.setConfig(config);
  }

  getCardSize() {
    return this._zoomed ? super.getCardSize() : 2;
  }

  getGridOptions() {
    return this._zoomed ? super.getGridOptions() : { columns: 6, min_columns: 4, rows: 'auto' };
  }

  _compact() {
    return !this._zoomed;
  }

  _detailButton(t) {
    var label = this._zoomed ? t.show_compact : t.show_full;
    return `<button class="detail" title="${socialEsc(label)}" aria-label="${socialEsc(label)}">` +
      `<ha-icon icon="mdi:${this._zoomed ? 'arrow-collapse' : 'arrow-expand'}"></ha-icon></button>`;
  }

  _toggleDetail(ev) {
    ev.stopPropagation();
    this._setZoom(!this._zoomed);
    // Keyboard use (no click count) keeps the focus on the button, without scrolling the page.
    if (!ev.detail) this._root.querySelector('.detail')?.focus?.({ preventScroll: true });
  }

  _setZoom(zoomed) {
    this._zoomed = zoomed;
    if (!zoomed) this._open = null;
    this._headerKey = null;
    this._render();
  }

  _render() {
    super._render();
    this._root?.querySelector('ha-card')?.classList.toggle('mini', this._compact());
  }
}
