// ── The illustration: a creator's corner outdoors — a ring light, a phone filming on its tripod, a plant ──────────
// Drawn in a 200 × 80 box whose bottom 5 units overlap the floor strip; everything stands at y = 75. Every animation
// lasts 8 s or a divisor of it, so a recording of 8 s loops. The scene follows the status of the period
// (data-scene on the header): `up` hearts, +1 and play bubbles rise from the phone, `down` grey hearts fall,
// `flat` the phone films quietly, `idle` (no data) the phone is off and the light is out.

export var SOCIAL_STARS = [[8, 8], [26, 22], [44, 6], [62, 28], [80, 12], [98, 4], [110, 30], [134, 8], [160, 20], [178, 6], [194, 14]];

export var SOCIAL_STATUS_COLOR = {
  up: 'var(--success-color, #43a047)',
  flat: 'var(--info-color, #039be5)',
  down: 'var(--error-color, #db4437)',
  unknown: 'var(--disabled-text-color, #9e9e9e)',
};

export function socialCloud(cls, x, y, s) {
  return `<g class="cloud ${cls}"><path transform="translate(${x} ${y}) scale(${s})" ` +
    'd="M-14,4 C-17,4 -18,0 -14.5,-1 C-14,-5 -8,-6 -6,-3 C-4,-8 4,-8 5,-2 C9,-3 12,0 10,4 Z"/></g>';
}

export var SOCIAL_HEART = 'd="M0,-1.2 C-1.2,-3.4 -4.2,-2.6 -4.2,0 C-4.2,2.1 -1.7,3.4 0,5 C1.7,3.4 4.2,2.1 4.2,0 C4.2,-2.6 1.2,-3.4 0,-1.2 Z"';

// What rises from the phone (up) or falls (down): each piece at its own place, delay and size.
export function socialBubbles() {
  return '<g class="rise">' +
    `<g transform="translate(162 48) scale(1.45)"><g class="b b1"><path class="heart" ${SOCIAL_HEART}/></g></g>` +
    '<g transform="translate(172 53) scale(1.45)"><g class="b b2"><circle class="plus" r="4"/><text class="plus-t" y="1.5" text-anchor="middle">+1</text></g></g>' +
    `<g transform="translate(181 46) scale(1.45)"><g class="b b3"><path class="heart pale" ${SOCIAL_HEART} transform="scale(.8)"/></g></g>` +
    '<g transform="translate(167 40) scale(1.45)"><g class="b b4"><circle class="playb" r="3.4"/><path class="playt" d="M-1.1,-1.8 V1.8 L1.8,0 Z"/></g></g>' +
    '</g>' +
    '<g class="fall">' +
    `<g transform="translate(165 38) scale(1.45)"><g class="b b1"><path class="heart grey" ${SOCIAL_HEART}/></g></g>` +
    `<g transform="translate(177 34) scale(1.45)"><g class="b b3"><path class="heart grey" ${SOCIAL_HEART} transform="scale(.8)"/></g></g>` +
    '</g>';
}

// Each card instance passes its own uid, so the moon's mask id never clashes with another card on the page.
export var socialScene = (uid) =>
  '<svg class="scene" viewBox="0 0 200 80" preserveAspectRatio="xMaxYMax slice" aria-hidden="true" focusable="false">' +
  '<g class="stars">' + SOCIAL_STARS.map((s, i) => `<circle class="${i % 3 ? '' : 'tw'}" cx="${s[0]}" cy="${s[1]}" r=".6"/>`).join('') + '</g>' +
  '<g class="sun"><circle cx="139" cy="11" r="8.5" opacity=".28"/><circle cx="139" cy="11" r="5.5"/><g transform="translate(139 11) scale(0.55)"><path d="M0 -12v-4M0 12v4M-12 0h-4M12 0h4M-8.5 -8.5l-2.8 -2.8M8.5 -8.5l2.8 -2.8M-8.5 8.5l-2.8 2.8M8.5 8.5l2.8 2.8" fill="none" stroke="#ffb512" stroke-width="2.2" stroke-linecap="round"/><path d="M-7 -3Q-5 -8 1 -8" fill="none" stroke="#fff5bf" stroke-linecap="round" stroke-width="1.5"/></g></g>' +
  `<mask id="social-moon-${uid}"><rect width="200" height="80" fill="#fff"/><circle cx="142" cy="8.8" r="4.6" fill="#000"/></mask>` +
  `<g class="moon"><circle cx="139" cy="11" r="8" opacity=".12"/><circle cx="139" cy="11" r="5.2" mask="url(#social-moon-${uid})"/></g>` +
  '<g class="clouds">' + socialCloud('c1', 66, 14, 0.9) + socialCloud('c2', 30, 30, 0.6) + '</g>' +
  '<path class="hill" d="M0,75 C30,70 52,62 82,63 C110,64 130,55 160,57 C180,58 190,54 200,55 L200,75 Z"/>' +
  // The ring light: its glow, the ring, the pole and its feet.
  '<g class="light"><circle class="glow" cx="120" cy="27" r="13"/><circle class="ring" cx="120" cy="27" r="8"/>' +
  '<path class="pole" d="M120,35 V75 M114,75 L120,70 L126,75"/></g>' +
  // The tripod and the phone filming.
  '<g class="tripod"><path class="legs" d="M146,75 L152,59 L158,75 M152,59 V75"/><rect class="mount" x="149.5" y="57" width="5" height="2.4" rx=".6"/></g>' +
  '<g class="phone"><rect class="case" x="144" y="33" width="16" height="24" rx="2.6"/><rect class="screen" x="145.6" y="35" width="12.8" height="20" rx="1.2"/>' +
  '<path class="play" d="M149.6,41.5 V48.5 L155.6,45 Z"/><circle class="rec" cx="157" cy="37.4" r="1"/></g>' +
  // The plant, bottom right.
  '<g class="plant"><path class="leaf" d="M189,67 C184,63 183,58 186,55 C189,58 190,62 189,67 Z"/>' +
  '<path class="leaf l2" d="M189.5,67 C194,63 196,59 194,55 C190,58 189,62 189.5,67 Z"/>' +
  '<path class="pot" d="M184.5,66.5 H194.5 L193,75 H186 Z"/></g>' +
  socialBubbles() +
  '</svg>';

export function socialStatusColor(status) {
  return SOCIAL_STATUS_COLOR[status] || SOCIAL_STATUS_COLOR.unknown;
}
