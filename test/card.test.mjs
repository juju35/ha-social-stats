// Unit tests of the cards' logic: the assembled bundle runs in a small sandbox (no browser), its top-level functions
// are read back from it. Run `node scripts/build-frontend.mjs` first.
// Loose deep equality: the sandbox has its own Array and Object, so prototypes never match (values still do).
import assert from "node:assert";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const BUNDLE = new URL("../custom_components/social_stats/frontend/social-card.js", import.meta.url);

function load() {
  const defined = {};
  const sandbox = {
    console: { info() {}, log() {}, warn() {} },
    navigator: { language: "en" },
    window: {},
    HTMLElement: class {},
    customElements: { define: (tag, cls) => (defined[tag] = cls), get: (tag) => defined[tag] },
    document: { createElement: () => ({}) },
    Intl,
    Date,
  };
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  const names = [
    "socialParseHistory", "socialPeriodStats", "socialBestDay", "socialEta", "socialStatus", "socialPath", "socialAutoGoal",
    "socialAccountsOf", "socialReadAccount", "socialFindAccounts", "socialSafeUrl", "socialSigned", "socialCompact",
    "socialLang", "socialNight", "socialEditorSchema", "SocialI18n", "SOCIAL_DAY", "SOCIAL_SAMPLES", "socialFetchHistory",
    "SOCIAL_HISTORY", "socialFmt", "SocialCard",
  ];
  vm.runInContext(`${readFileSync(BUNDLE, "utf8")}\n;globalThis.__x = { ${names.join(", ")} };`, sandbox);
  return { ...sandbox.__x, defined, cards: sandbox.window.customCards };
}

const x = load();
const DAY = x.SOCIAL_DAY;
const NOW = Date.UTC(2026, 11, 6, 17, 0, 0);

test("both cards and the editor are defined and listed in the card picker", () => {
  for (const tag of ["social-card", "social-mini-card", "social-card-editor"]) assert.ok(x.defined[tag], tag);
  assert.deepEqual(x.cards.map((c) => c.type), ["social-card", "social-mini-card"]);
  assert.ok(x.cards.every((c) => c.preview === true));
});

test("history answers are read in both the compressed and the full format, numbers only, sorted", () => {
  const compressed = { "sensor.a": [{ s: "12", lu: 200 }, { s: "unavailable", lu: 250 }, { s: "10", lu: 100 }] };
  assert.deepEqual(x.socialParseHistory(compressed, "sensor.a"), [{ t: 100000, v: 10 }, { t: 200000, v: 12 }]);
  const full = { "sensor.a": [{ state: "5", last_changed: "2026-12-01T00:00:00Z" }] };
  assert.deepEqual(x.socialParseHistory(full, "sensor.a"), [{ t: Date.parse("2026-12-01T00:00:00Z"), v: 5 }]);
  assert.deepEqual(x.socialParseHistory({}, "sensor.a"), []);
});

test("the change of a period starts from the value at its start", () => {
  const points = [
    { t: NOW - 10 * DAY, v: 900 },
    { t: NOW - 6 * DAY, v: 950 },
    { t: NOW - 2 * DAY, v: 990 },
  ];
  const week = x.socialPeriodStats(points, 1000, "7d", NOW);
  assert.strictEqual(week.delta, 100);
  assert.strictEqual(week.partial, false);
  assert.strictEqual(Math.round(week.perDay * 7), 100);
  assert.strictEqual(week.series.length, x.SOCIAL_SAMPLES["7d"] + 1);
  assert.strictEqual(week.series.at(-1), 1000);
  const day = x.socialPeriodStats(points, 1000, "24h", NOW);
  assert.strictEqual(day.delta, 10);
});

test("a history shorter than the period starts from its first point, and says so", () => {
  const stats = x.socialPeriodStats([{ t: NOW - 2 * DAY, v: 980 }], 1000, "30d", NOW);
  assert.strictEqual(stats.delta, 20);
  assert.strictEqual(stats.partial, true);
  assert.strictEqual(Math.round(stats.perDay), 10);
});

test("without any history the change is unknown, never zero", () => {
  const stats = x.socialPeriodStats([], 1000, "7d", NOW);
  assert.strictEqual(stats.delta, null);
  assert.strictEqual(stats.perDay, null);
  const none = x.socialPeriodStats([], null, "7d", NOW);
  assert.strictEqual(none.delta, null);
  assert.deepEqual(none.series, []);
});

test("best day, goal and pace", () => {
  const points = [
    { t: NOW - 3 * DAY, v: 100 },
    { t: NOW - 2 * DAY, v: 110 },
    { t: NOW - 1 * DAY, v: 160 },
  ];
  const best = x.socialBestDay(points, 170, NOW);
  assert.strictEqual(best.gain, 50);
  assert.strictEqual(x.socialEta(200, 170, 10), 3);
  assert.strictEqual(x.socialEta(200, 170, 0), null);
  assert.strictEqual(x.socialEta(200, 250, 10), null);
  assert.strictEqual(x.socialAutoGoal(12340), 15000);
  assert.strictEqual(x.socialAutoGoal(20610), 25000);
  assert.strictEqual(x.socialAutoGoal(25480), 30000);
  assert.strictEqual(x.socialAutoGoal(950), 1000);
  assert.strictEqual(x.socialAutoGoal(1000), 2000);
  assert.strictEqual(x.socialAutoGoal(0), 10);
  assert.strictEqual(x.socialAutoGoal(2400000), 2500000);
});

test("the best day counts one calendar day, carried over the days without change", () => {
  const day = (n, h = 12) => new Date(2026, 10, n, h).getTime();
  const now = day(30, 18);
  // The +30 recorded on the 24th belongs to that day, the quiet days before carry 100; the 28th gains +20.
  const points = [
    { t: day(20), v: 100 },
    { t: day(24), v: 130 },
    { t: day(27, 23), v: 135 },
    { t: day(28, 9), v: 150 },
    { t: day(28, 20), v: 155 },
  ];
  const best = x.socialBestDay(points, 156, now);
  assert.strictEqual(best.gain, 30);
  assert.strictEqual(new Date(best.t).getDate(), 24);
  const steady = x.socialBestDay([{ t: day(1), v: 10 }, { t: day(5), v: 12 }], 12, now);
  assert.strictEqual(steady.gain, 2);
  // Nothing known before the day: no gain can be told.
  assert.strictEqual(x.socialBestDay([{ t: day(30, 1), v: 10 }], 15, now), null);
  assert.strictEqual(x.socialBestDay([], 15, now), null);
});

test("the status of the header follows the sum of the known changes", () => {
  assert.strictEqual(x.socialStatus([10, -2, null]), "up");
  assert.strictEqual(x.socialStatus([0, 0]), "flat");
  assert.strictEqual(x.socialStatus([-5, 2]), "down");
  assert.strictEqual(x.socialStatus([null]), "unknown");
  assert.strictEqual(x.socialStatus([]), "unknown");
});

test("a flat or too short series still draws, or draws nothing", () => {
  assert.strictEqual(x.socialPath([5], 100, 18), null);
  assert.match(x.socialPath([5, 5, 5], 100, 18), /^M0\.0,9\.0 L50\.0,9\.0 L100\.0,9\.0$/);
});

const HASS = {
  states: {
    "sensor.tt": { state: "25480", attributes: { social_platform: "tiktok", likes: 1120000, display_name: "Lab" } },
    "sensor.yt": { state: "12340", attributes: { social_platform: "youtube", views: 1482300, posts: 214, display_name: "Lab", url: "https://www.youtube.com/@lab" } },
    "sensor.ig": { state: "unknown", attributes: { social_platform: "instagram", posts: 486 } },
    "sensor.other_youtube_subs": { state: "40", attributes: {} },
    "sensor.temperature": { state: "21", attributes: {} },
  },
};

test("accounts: the integration's sensors in platform order, or the configured list", () => {
  assert.deepEqual(x.socialFindAccounts(HASS), ["sensor.yt", "sensor.ig", "sensor.tt"]);
  assert.deepEqual(x.socialAccountsOf({}, HASS).map((a) => a.entity), ["sensor.yt", "sensor.ig", "sensor.tt"]);
  assert.deepEqual(x.socialAccountsOf({ entity: "sensor.tt" }, HASS), [{ entity: "sensor.tt" }]);
  assert.deepEqual(
    x.socialAccountsOf({ accounts: ["sensor.yt", { entity: "sensor.other_youtube_subs", goal: 100 }, { name: "no entity" }] }, HASS),
    [{ entity: "sensor.yt" }, { entity: "sensor.other_youtube_subs", goal: 100 }],
  );
});

test("an account reads its platform, its second figure and its availability", () => {
  const yt = x.socialReadAccount({ entity: "sensor.yt" }, HASS, { secondary_metric: "auto" });
  assert.strictEqual(yt.platform, "youtube");
  assert.strictEqual(yt.metric, "views");
  assert.strictEqual(yt.secondary, 1482300);
  assert.strictEqual(yt.available, true);
  assert.strictEqual(yt.integration, true);
  const posts = x.socialReadAccount({ entity: "sensor.yt" }, HASS, { secondary_metric: "posts" });
  assert.strictEqual(posts.secondary, 214);
  const ig = x.socialReadAccount({ entity: "sensor.ig" }, HASS, { secondary_metric: "auto" });
  assert.strictEqual(ig.available, false);
  assert.strictEqual(ig.value, null);
  // A sensor of another integration: the platform is guessed from its id, its goal comes from the config.
  const other = x.socialReadAccount({ entity: "sensor.other_youtube_subs", goal: 100 }, HASS, {});
  assert.strictEqual(other.platform, "youtube");
  assert.strictEqual(other.goal, 100);
  assert.strictEqual(other.metric, "none");
  const missing = x.socialReadAccount({ entity: "sensor.gone" }, HASS, {});
  assert.strictEqual(missing.found, false);
  assert.strictEqual(missing.platform, "other");
});

test("only https profile links are opened", () => {
  assert.strictEqual(x.socialSafeUrl("https://www.instagram.com/lab/"), "https://www.instagram.com/lab/");
  assert.strictEqual(x.socialSafeUrl("javascript:alert(1)"), "");
  assert.strictEqual(x.socialSafeUrl('https://x.y/"><script>'), "");
  assert.strictEqual(x.socialSafeUrl(undefined), "");
});

test("numbers keep their sign and the locale's way", () => {
  assert.strictEqual(x.socialSigned(1240, "en"), "+1,240");
  assert.strictEqual(x.socialSigned(-35, "en"), "−35");
  assert.strictEqual(x.socialSigned(0, "en"), "0");
  assert.strictEqual(x.socialCompact(58430, "en"), "58.4K");
  assert.strictEqual(x.socialCompact(null, "en"), "—");
});

test("language and night follow the card, then Home Assistant", () => {
  assert.strictEqual(x.socialLang({ language: "fr-FR" }, {}), "fr");
  assert.strictEqual(x.socialLang({ language: "fr" }, { language: "de" }), "de");
  assert.strictEqual(x.socialLang({ language: "sr-Latn" }, {}), "sr-Latn");
  assert.strictEqual(x.socialLang({ language: "xx" }, {}), "en");
  assert.strictEqual(x.socialNight({ themes: { darkMode: true } }, {}), true);
  assert.strictEqual(x.socialNight({ themes: { darkMode: true } }, { illustration_theme: "day" }), false);
  assert.strictEqual(x.socialNight({ themes: { darkMode: false } }, { illustration_theme: "night" }), true);
});

test("every language has the keys and placeholders of English", () => {
  const keys = (o, p = "") => Object.entries(o).flatMap(([k, v]) => (typeof v === "object" ? keys(v, `${p}${k}.`) : [`${p}${k}`]));
  const holes = (s) => (String(s).match(/\{\w+\}/g) || []).sort().join();
  const get = (o, path) => path.split(".").reduce((a, k) => a[k], o);
  const en = x.SocialI18n.en;
  const expected = keys(en).sort();
  assert.strictEqual(Object.keys(x.SocialI18n).length, 22);
  for (const [lang, table] of Object.entries(x.SocialI18n)) {
    assert.deepEqual(keys(table).sort(), expected, lang);
    for (const k of expected) {
      assert.ok(String(get(table, k)).trim(), `${lang} ${k}`);
      assert.strictEqual(holes(get(table, k)), holes(get(en, k)), `${lang} ${k}`);
    }
  }
});

test("the mini card's editor offers its account; the full card's does not", () => {
  const t = x.SocialI18n.en;
  assert.strictEqual(x.socialEditorSchema(t, true)[0].name, "entity");
  assert.ok(!x.socialEditorSchema(t, false).some((f) => f.name === "entity"));
  assert.ok(!x.socialEditorSchema(t, false).some((f) => f.name === "accounts"), "accounts stays YAML-only");
});

test("the history of a set of entities is asked once and shared", async () => {
  let calls = 0;
  const hass = {
    callWS: (msg) => {
      calls += 1;
      assert.strictEqual(msg.type, "history/history_during_period");
      assert.strictEqual(msg.minimal_response, true);
      return Promise.resolve({ "sensor.a": [{ s: "1", lu: 1 }] });
    },
  };
  const a = await x.socialFetchHistory(hass, ["sensor.a"], NOW);
  const b = await x.socialFetchHistory(hass, ["sensor.a"], NOW + 1000);
  assert.strictEqual(calls, 1);
  assert.deepEqual(a, b);
  await x.socialFetchHistory(hass, ["sensor.a"], NOW + 11 * 60000);
  assert.strictEqual(calls, 2);
});

test("a failed history request is not kept", async () => {
  const hass = { callWS: () => Promise.reject(new Error("no recorder")) };
  await assert.rejects(x.socialFetchHistory(hass, ["sensor.b"], NOW));
  assert.strictEqual(Object.keys(x.SOCIAL_HISTORY).includes("sensor.b"), false);
});

test("a change of a second figure redraws the card, without a change of followers", () => {
  const card = new x.SocialCard();
  card._config = { accounts: ["sensor.yt"] };
  const hass = { states: { "sensor.yt": { state: "10", attributes: { social_platform: "youtube", views: 100 } } } };
  card._hass = hass;
  const before = card._signature(hass);
  const after = card._signature({ states: { "sensor.yt": { state: "10", attributes: { social_platform: "youtube", views: 101 } } } });
  assert.notStrictEqual(before, after);
});

test("the history is read again as soon as the accounts change", () => {
  const card = new x.SocialCard();
  let loads = 0;
  card._loadHistory = () => {
    loads += 1;
  };
  const states = { "sensor.a": { state: "1", attributes: {} }, "sensor.b": { state: "2", attributes: {} } };
  card._hass = { states };
  card._config = { accounts: ["sensor.a"] };
  card._visible = true;
  card._historyAt = Date.now();
  card._historyIds = "sensor.a";
  card._reloadIfAccountsChanged();
  assert.strictEqual(loads, 0);
  card._config = { accounts: ["sensor.a", "sensor.b"] };
  card._reloadIfAccountsChanged();
  assert.strictEqual(loads, 1);
  // Not yet on screen: the first visibility loads it.
  card._visible = false;
  card._config = { accounts: ["sensor.b"] };
  card._reloadIfAccountsChanged();
  assert.strictEqual(loads, 1);
});

test("a card on screen before its sensors loads their history once they appear", () => {
  const card = new x.SocialCard();
  let loads = 0;
  card._loadHistory = () => {
    loads += 1;
    card._historyIds = card._historyKey();
  };
  card._config = { accounts: ["sensor.a"] };
  card._visible = true;
  card._hass = { states: {} };
  card._reloadIfAccountsChanged();
  assert.strictEqual(loads, 0);
  card._hass = { states: { "sensor.a": { state: "1", attributes: {} } } };
  card._reloadIfAccountsChanged();
  assert.strictEqual(loads, 1);
  card._reloadIfAccountsChanged();
  assert.strictEqual(loads, 1);
});

test("the tiles name their network for screen readers", () => {
  const card = new x.SocialCard();
  const html = card._tileHtml(
    x.SocialI18n.en,
    { entity: "sensor.yt", name: "Lab", network: "YouTube", platform: "youtube", color: "#e53935", available: true, value: 12340, status: "up", delta: 5, metric: "none", secondary: null, stats: null, goal: null },
    0,
    "en",
    {},
  );
  assert.match(html, /aria-label="YouTube · Lab, 12,340"/);
});

test("visual editor: schema and labels set again once the language's translations are in", () => {
  // Until its file has loaded, a language reads the English texts (scripts/i18n-split.mjs).
  const fr = { ...x.SocialI18n.fr.editor };
  for (const k of Object.keys(fr)) x.SocialI18n.fr.editor[k] = x.SocialI18n.en.editor[k];
  try {
    const ed = new x.defined["social-card-editor"]();
    ed.appendChild = () => {};
    ed._form = { addEventListener() {} };
    ed._hass = { language: "en", locale: { language: "en" }, states: {} };
    const config = { type: "custom:social-card", language: "fr" };
    ed.setConfig(config);
    const form = ed._form;
    const [schema, label] = [form.schema, form.computeLabel];
    const field = Object.keys(fr).find((k) => fr[k] !== x.SocialI18n.en.editor[k]);
    assert.equal(label({ name: field }), x.SocialI18n.en.editor[field]);
    Object.assign(x.SocialI18n.fr.editor, fr);
    // The redraw the translations loader asks for once the file is in.
    ed.setConfig(config);
    assert.notEqual(form.computeLabel, label);
    assert.equal(form.computeLabel({ name: field }), fr[field]);
    const kept = form.schema;
    ed.setConfig(config);
    assert.equal(form.schema, kept, "set again only when it changes");
    assert.ok(schema);
  } finally {
    Object.assign(x.SocialI18n.fr.editor, fr);
  }
});

test("charter: no filled button — outlines on a see-through face, the frosted banner buttons kept", () => {
  const css = x.SocialCard._styles();
  for (const [, sel, body] of css.matchAll(/([^{}]*(?:button|\.hbtn|\.detail|\.seg-b|\.open)[^{}]*)\{([^}]*)\}/g)) {
    if (/:hover|:focus/.test(sel)) continue;
    const bg = body.match(/background(?:-color)?:\s*([^;]+)/);
    if (!bg) continue;
    // The round buttons on the illustrated banner keep their frosted face.
    if (/\.hero/.test(sel) && /^(rgba\(255,\s*255,\s*255,\s*\.\d+\)|none)$/.test(bg[1].trim())) continue;
    assert.equal(bg[1].trim(), "transparent", `${sel.trim()} is filled: ${bg[1]}`);
  }
  assert.match(css, /\.open \{[^}]*border-radius: 18px;[^}]*font-size: 13px; font-weight: 500;[^}]*border: 1px solid color-mix\(in srgb, var\(--primary-color\) 60%, transparent\)/);
  assert.match(css, /\.seg-b\[aria-selected="true"\] \{[^}]*background: transparent; box-shadow: inset 0 0 0 1px color-mix\(in srgb, var\(--primary-color\) 60%/);
  assert.match(css, /\.tile \{[^}]*border-radius: 10px/);
});
