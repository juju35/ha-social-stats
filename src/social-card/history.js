// ── History: the counts of the last 30 days, read from the recorder, and what the cards work out of them ────────
// One request covers every period (24 h, 7 days, 30 days): the cards of a page share it for HISTORY_TTL, and a card
// asks for it only once it is visible (a card in a folded section or another tab costs nothing).
export var SOCIAL_DAY = 86400000;
export var SOCIAL_PERIOD_MS = { '24h': SOCIAL_DAY, '7d': 7 * SOCIAL_DAY, '30d': 30 * SOCIAL_DAY };
// Points of the small curves at the foot of the tiles, per period.
export var SOCIAL_SAMPLES = { '24h': 24, '7d': 28, '30d': 30 };
export var SOCIAL_HISTORY_TTL = 10 * 60000;
export var SOCIAL_HISTORY = {};

// The points of one entity in a history/history_during_period answer: [{t, v}] sorted by time, numbers only.
// The answer is compressed ({s, lu}) with minimal_response, or full states ({state, last_changed}).
export function socialParseHistory(result, entityId) {
  var rows = (result && result[entityId]) || [];
  var points = [];
  for (var r of rows) {
    if (!r) continue;
    var state = r.s !== undefined ? r.s : r.state;
    var v = Number(state);
    if (state === null || state === '' || !Number.isFinite(v)) continue;
    var t = r.lu !== undefined ? r.lu * 1000 : r.lc !== undefined ? r.lc * 1000 : Date.parse(r.last_updated || r.last_changed);
    if (Number.isFinite(t)) points.push({ t: t, v: v });
  }
  return points.sort((a, b) => a.t - b.t);
}

// Fetches the last 30 days of these entities, shared by the cards that ask for the same ones within the TTL.
export function socialFetchHistory(hass, ids, now) {
  var key = ids.slice().sort().join('|');
  var at = now || Date.now();
  var cached = SOCIAL_HISTORY[key];
  if (cached && at - cached.at < SOCIAL_HISTORY_TTL) return cached.promise;
  var promise = Promise.resolve()
    .then(() =>
      hass.callWS({
        type: 'history/history_during_period',
        start_time: new Date(at - SOCIAL_PERIOD_MS['30d'] - SOCIAL_DAY).toISOString(),
        end_time: new Date(at).toISOString(),
        entity_ids: ids,
        minimal_response: true,
        no_attributes: true,
        significant_changes_only: false,
      }),
    )
    .then((result) => {
      var out = {};
      for (var id of ids) out[id] = socialParseHistory(result, id);
      return out;
    })
    .catch((err) => {
      // Not kept: the next visible card asks again.
      delete SOCIAL_HISTORY[key];
      throw err;
    });
  SOCIAL_HISTORY[key] = { at: at, promise: promise };
  return promise;
}

// The value at time `t`: the last point at or before it.
export function socialValueAt(points, t) {
  var v = null;
  for (var p of points) {
    if (p.t > t) break;
    v = p.v;
  }
  return v;
}

// What a period shows for one account: the change, the curve, the average per day and whether the history covers
// the whole period. With no history, the change is unknown (null), never a made-up zero.
export function socialPeriodStats(points, current, period, now) {
  var span = SOCIAL_PERIOD_MS[period] || SOCIAL_PERIOD_MS['7d'];
  var start = now - span;
  var all = (points || []).filter((p) => p.t <= now);
  // Nothing recorded yet (a new sensor, a recorder that excludes it): no change to show.
  if (!all.length) return { delta: null, baseline: null, perDay: null, series: [], partial: true, current: current };
  if (current != null && (!all.length || all[all.length - 1].v !== current)) all = all.concat([{ t: now, v: current }]);
  var before = socialValueAt(all, start);
  var inside = all.filter((p) => p.t > start);
  var baseline = before !== null ? before : inside.length ? inside[0].v : null;
  var from = before !== null ? start : inside.length ? inside[0].t : now;
  var last = current != null ? current : all.length ? all[all.length - 1].v : null;
  var delta = baseline === null || last === null ? null : last - baseline;
  // A history shorter than an hour tells nothing per day yet.
  var covered = now - from;
  var perDay = delta === null || covered < 3600000 ? null : delta / Math.max(covered, 3600000) * SOCIAL_DAY;
  var n = SOCIAL_SAMPLES[period] || 24;
  var series = [];
  if (baseline !== null) {
    for (var i = 0; i <= n; i++) {
      var t = start + (span * i) / n;
      var v = socialValueAt(all, t);
      series.push(v === null ? baseline : v);
    }
    series[series.length - 1] = last;
  }
  return { delta: delta, baseline: baseline, perDay: perDay, series: series, partial: before === null, current: last };
}

// The best day of the history: the largest gain of one calendar day (local time), with the day it happened. The
// recorder keeps changes only, so the value at the end of the day before is the last point before the day starts
// (carried over the days without change): a gain is never spread over several days, nor a quiet day skipped.
export function socialBestDay(points, current, now) {
  var all = (points || []).filter((p) => p.t <= now);
  if (current != null) all = all.concat([{ t: now, v: current }]);
  var ends = new Map();
  for (var p of all) {
    var d = new Date(p.t);
    ends.set(new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime(), p);
  }
  var best = null;
  for (var [start, last] of ends) {
    var before = socialValueAt(all, start - 1);
    if (before === null) continue;
    var gain = last.v - before;
    if (gain > 0 && (!best || gain > best.gain)) best = { gain: gain, t: last.t };
  }
  return best;
}

// Days before the goal at the current pace, or null when the account does not grow.
export function socialEta(goal, current, perDay) {
  if (!goal || current == null || !perDay || perDay <= 0 || goal <= current) return null;
  return Math.ceil((goal - current) / perDay);
}

// The status of a set of accounts: growing, stable or declining over the period, `unknown` without history.
export function socialStatus(deltas) {
  var known = deltas.filter((d) => d !== null && d !== undefined);
  if (!known.length) return 'unknown';
  var sum = known.reduce((a, b) => a + b, 0);
  return sum > 0 ? 'up' : sum < 0 ? 'down' : 'flat';
}

// A curve as an SVG path in a w × h box (null with less than two points).
export function socialPath(series, w, h, pad) {
  var pts = (series || []).filter((v) => v !== null && Number.isFinite(v));
  if (pts.length < 2) return null;
  var top = pad || 1;
  var min = Math.min(...pts), max = Math.max(...pts), range = max - min || 1;
  var y = (v) => (max === min ? h / 2 : h - top - ((v - min) / range) * (h - 2 * top));
  return pts.map((v, i) => `${i ? 'L' : 'M'}${((i / (pts.length - 1)) * w).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
}
