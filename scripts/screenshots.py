"""Render the Social Stats cards with mock accounts and save the README screenshots.

Usage: python scripts/screenshots.py  (needs `pip install playwright pillow` and `playwright install chromium`;
CHROMIUM_PATH=/path/to/chrome to use another browser)
A screenshot is rewritten only when its decoded pixels change, so a re-render never commits identical images.
The clock is frozen on 6 December 2026 in Paris; the history the cards read is generated from it, so every change,
curve and goal stays the same from one run to the next.
"""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARD_JS = (ROOT / "custom_components/social_stats/frontend/social-card.js").read_text()
NOW = "2026-12-06T18:00:00+01:00"
NOW_MS = 1796576400000
WIDTH = 460

THEMES = {
    "light": {
        "--primary-background-color": "#e8eaed",
        "--secondary-background-color": "#ececec",
        "--card-background-color": "#ffffff",
        "--primary-text-color": "#212121",
        "--secondary-text-color": "#727272",
        "--divider-color": "rgba(0,0,0,.12)",
    },
    "dark": {
        "--primary-background-color": "#111111",
        "--secondary-background-color": "#282828",
        "--card-background-color": "#1c1c1c",
        "--primary-text-color": "#e1e1e1",
        "--secondary-text-color": "#9b9b9b",
        "--divider-color": "rgba(225,225,225,.12)",
    },
}
COMMON = {
    "--primary-color": "#03a9f4",
    "--info-color": "#039be5",
    "--success-color": "#43a047",
    "--warning-color": "#ffa600",
    "--error-color": "#db4437",
    "--disabled-text-color": "#9e9e9e",
    "--text-primary-color": "#ffffff",
}

# Material Design Icons used by the cards (@mdi/js).
ICONS = {
    "account-multiple-plus": "M19 17V19H7V17S7 13 13 13 19 17 19 17M16 8A3 3 0 1 0 13 11A3 3 0 0 0 16 8M19.2 13.06A5.6 5.6 0 0 1 21 17V19H24V17S24 13.55 19.2 13.06M18 5A2.91 2.91 0 0 0 17.11 5.14A5 5 0 0 1 17.11 10.86A2.91 2.91 0 0 0 18 11A3 3 0 0 0 18 5M8 10H5V7H3V10H0V12H3V15H5V12H8Z",
    "account-group": "M12,5.5A3.5,3.5 0 0,1 15.5,9A3.5,3.5 0 0,1 12,12.5A3.5,3.5 0 0,1 8.5,9A3.5,3.5 0 0,1 12,5.5M5,8C5.56,8 6.08,8.15 6.53,8.42C6.38,9.85 6.8,11.27 7.66,12.38C7.16,13.34 6.16,14 5,14A3,3 0 0,1 2,11A3,3 0 0,1 5,8M19,8A3,3 0 0,1 22,11A3,3 0 0,1 19,14C17.84,14 16.84,13.34 16.34,12.38C17.2,11.27 17.62,9.85 17.47,8.42C17.92,8.15 18.44,8 19,8M5.5,18.25C5.5,16.18 8.41,14.5 12,14.5C15.59,14.5 18.5,16.18 18.5,18.25V20H5.5V18.25M0,20V18.5C0,17.11 1.89,15.94 4.45,15.6C3.86,16.28 3.5,17.22 3.5,18.25V20H0M24,20H20.5V18.25C20.5,17.22 20.14,16.28 19.55,15.6C22.11,15.94 24,17.11 24,18.5V20Z",
    "refresh": "M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z",
    "close": "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
    "arrow-expand": "M10,21V19H6.41L10.91,14.5L9.5,13.09L5,17.59V14H3V21H10M14.5,10.91L19,6.41V10H21V3H14V5H17.59L13.09,9.5L14.5,10.91Z",
    "arrow-collapse": "M19.5,3.09L15,7.59V4H13V11H20V9H16.41L20.91,4.5L19.5,3.09M4,13V15H7.59L3.09,19.5L4.5,20.91L9,16.41V20H11V13H4Z",
    "open-in-new": "M14,3V5H17.59L7.76,14.83L9.17,16.24L19,6.41V10H21V3M19,19H5V5H12V3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V12H19V19Z",
}

# Minimal stand-ins for Home Assistant's <ha-card> and <ha-icon>.
HA_ELEMENTS = """
const ICONS = %s;
customElements.define("ha-card", class extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML =
      "<style>:host{display:block;background:var(--card-background-color);border-radius:12px;" +
      "border:1px solid var(--divider-color);color:var(--primary-text-color);overflow:hidden}</style><slot></slot>";
  }
});
customElements.define("ha-icon", class extends HTMLElement {
  connectedCallback() {
    const path = ICONS[(this.getAttribute("icon") || "").replace("mdi:", "")] || "";
    this.style.display = "inline-flex";
    this.innerHTML = '<svg viewBox="0 0 24 24" style="width:var(--mdc-icon-size,24px);height:var(--mdc-icon-size,24px);fill:currentColor"><path d="' + path + '"/></svg>';
  }
});
""" % json.dumps(ICONS)  # noqa: UP031 - percent-format keeps the embedded JS braces un-escaped

# Mock accounts: neutral names, never real ones. `trend` is the gain per day of the generated history.
ACCOUNTS = {
    "youtube": {
        "entity": "sensor.youtube_maker_lab_subscribers",
        "value": 12340,
        "trend": 26,
        "attributes": {
            "social_platform": "youtube",
            "config_entry_id": "mock-yt",
            "display_name": "Maker Lab",
            "username": "@makerlab",
            "url": "https://www.youtube.com/@makerlab",
            "views": 1482300,
            "posts": 214,
            "friendly_name": "YouTube · Maker Lab Subscribers",
        },
    },
    "instagram": {
        "entity": "sensor.instagram_maker_lab_followers",
        "value": 20610,
        "trend": 58,
        "attributes": {
            "social_platform": "instagram",
            "config_entry_id": "mock-ig",
            "display_name": "Maker Lab",
            "username": "@maker.lab",
            "url": "https://www.instagram.com/maker.lab/",
            "posts": 486,
            "following": 312,
            "friendly_name": "Instagram · Maker Lab Followers",
        },
    },
    "tiktok": {
        "entity": "sensor.tiktok_maker_lab_followers",
        "value": 25480,
        "trend": 0,
        "attributes": {
            "social_platform": "tiktok",
            "config_entry_id": "mock-tt",
            "display_name": "Maker Lab",
            "username": "@makerlab",
            "url": "https://www.tiktok.com/@makerlab",
            "likes": 1120000,
            "posts": 97,
            "following": 41,
            "friendly_name": "TikTok · Maker Lab Followers",
        },
    },
}

# Datasets: the trend of every account, per status the header plays.
DATASETS = {
    "up": {"youtube": 26, "instagram": 58, "tiktok": 0},
    "flat": {"youtube": 0, "instagram": 0, "tiktok": 0},
    "down": {"youtube": -4, "instagram": -21, "tiktok": -9},
}


def history(value, trend, seed):
    """Points every 4 hours over 31 days, ending on `value`: a steady trend with a fixed wobble, and a jump 3 days
    ago (the "best day")."""
    points = []
    steps = 31 * 6
    for i in range(steps, 0, -1):
        days = i / 6
        wobble = ((i * 7 + seed) % 5 - 2) * abs(trend) * 0.08
        jump = 3 * abs(trend) if trend > 0 and days > 3 else 0
        v = round(value - trend * days - jump + wobble)
        points.append({"s": str(v), "lu": (NOW_MS - i * 4 * 3600 * 1000) / 1000})
    return points


def mock(dataset="up", keep=None, unavailable=()):
    """States and history of the accounts for one dataset."""
    states, hist = {}, {}
    for seed, (key, acc) in enumerate(ACCOUNTS.items()):
        if keep and key not in keep:
            continue
        trend = DATASETS[dataset][key]
        state = "unavailable" if key in unavailable else str(acc["value"])
        states[acc["entity"]] = {"entity_id": acc["entity"], "state": state, "attributes": acc["attributes"]}
        hist[acc["entity"]] = history(acc["value"], trend, seed)
    return states, hist


SHOTS = [
    # The full card: the creator corner, the total over 7 days, a tile per account.
    {"file": "card", "theme": "light", "config": {}},
    {"file": "card-dark", "theme": "dark", "config": {}},
    # The detail popup of a tile, at the top of the card.
    {"file": "card-popup", "theme": "light", "config": {"period": "30d"}, "open": 1},
    {"file": "card-popup-dark", "theme": "dark", "config": {"period": "30d"}, "open": 1},
    # Without the illustration: the classic header.
    {"file": "card-classic", "theme": "light", "config": {"illustration": False, "period": "24h"}},
    {"file": "card-classic-dark", "theme": "dark", "config": {"illustration": False, "period": "24h"}},
    # The mini card, compact, then unfolded.
    {
        "file": "mini-card",
        "theme": "light",
        "config": {"entity": "sensor.instagram_maker_lab_followers"},
        "element": "social-mini-card",
        "width": 300,
    },
    {
        "file": "mini-card-dark",
        "theme": "dark",
        "config": {"entity": "sensor.instagram_maker_lab_followers"},
        "element": "social-mini-card",
        "width": 300,
    },
    {
        "file": "mini-card-zoom",
        "theme": "light",
        "config": {"entity": "sensor.instagram_maker_lab_followers"},
        "element": "social-mini-card",
        "zoom": True,
    },
    {
        "file": "mini-card-zoom-dark",
        "theme": "dark",
        "config": {"entity": "sensor.instagram_maker_lab_followers"},
        "element": "social-mini-card",
        "zoom": True,
    },
]

# One GIF per scene of the header: growing, stable, declining, and no data yet.
ANIMATIONS = [
    {"file": "scene-up", "config": {}, "dataset": "up", "width": 420, "header_only": True},
    {"file": "scene-flat", "config": {}, "dataset": "flat", "width": 420, "header_only": True},
    {"file": "scene-down", "config": {}, "dataset": "down", "width": 420, "header_only": True},
    {
        "file": "scene-idle",
        "config": {},
        "dataset": "up",
        "unavailable": ["youtube", "instagram", "tiktok"],
        "width": 420,
        "header_only": True,
    },
]


def _frames(path):
    """Decoded RGBA pixels of every frame, with each frame's duration: what the image looks like, not its bytes."""
    from PIL import Image, ImageSequence

    with Image.open(path) as image:
        return [
            (frame.info.get("duration"), frame.convert("RGBA").size, frame.convert("RGBA").tobytes())
            for frame in ImageSequence.Iterator(image)
        ]


def replace_if_changed(new, out):
    """Move the fresh render `new` onto `out` only when its pixels differ (or `out` is missing); return whether
    `out` changed. Encoders do not give the same bytes twice for the same image, which made the screenshots
    workflow commit images that looked exactly the same."""
    new, out = Path(new), Path(out)
    if out.exists() and _frames(new) == _frames(out):
        new.unlink()
        return False
    shutil.move(str(new), str(out))
    return True


# Pauses every animation at `t` ms and returns how many it paused. document.getAnimations() leaves out shadow trees,
# where the card's spinner lives: it kept turning in real time and each run gave other GIF frames.
PAUSE_ANIMATIONS = """(t) => {
  const all = (root) => [
    ...root.getAnimations(),
    ...[...root.querySelectorAll("*")].filter((el) => el.shadowRoot).flatMap((el) => all(el.shadowRoot)),
  ];
  const animations = all(document);
  for (const a of animations) { a.pause(); a.currentTime = t; }
  return animations.length;
}"""


def page_html(theme, width=WIDTH):
    variables = "".join(f"{k}:{v};" for k, v in {**THEMES[theme], **COMMON}.items())
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
  :root {{ {variables} }}
  body {{ margin: 0; padding: 16px; background: var(--primary-background-color); color: var(--primary-text-color);
         font-family: Roboto, "Segoe UI", Helvetica, Arial, sans-serif; width: {width}px; }}
</style></head><body><div id="root"></div></body></html>"""


def mount(context, shot):
    # A new page per capture: the card's top-level declarations would clash in a reused page.
    page = context.new_page()
    page.on("pageerror", lambda err, name=shot["file"]: print(f"{name}: page error: {err}"))
    page.clock.set_fixed_time(NOW)
    page.set_content(page_html(shot["theme"], shot.get("width", WIDTH)))
    page.add_script_tag(content=HA_ELEMENTS)
    page.add_script_tag(content=CARD_JS)
    states, hist = mock(shot.get("dataset", "up"), unavailable=shot.get("unavailable", ()))
    # The bot never shows a history older than the fixed clock: the cards fetch it once visible.
    page.evaluate(
        """({config, states, hist, lang, element, dark}) => {
          const el = document.createElement(element);
          el.setConfig({type: `custom:${element}`, ...config});
          el.hass = {states, entities: {}, language: lang, locale: {language: lang}, themes: {darkMode: dark},
                     callService: () => Promise.resolve(), callWS: () => Promise.resolve(hist)};
          document.getElementById("root").appendChild(el);
        }""",
        {
            "config": shot["config"],
            "states": states,
            "hist": hist,
            "lang": shot.get("lang", "en"),
            "element": shot.get("element", "social-card"),
            "dark": shot["theme"] == "dark",
        },
    )
    page.wait_for_timeout(150)
    if shot.get("zoom"):
        page.locator(".detail").click()
        page.mouse.move(0, 0)
    if shot.get("open") is not None:
        page.locator(f'.tile[data-i="{shot["open"]}"]').click()
        page.mouse.move(0, 0)
    return page


def animate(context, shot, *, fps=15, seconds=8):
    """Record the card's animations as a looping screenshots/<file>.gif (needs ffmpeg). Every animation is paused and
    stepped frame by frame, so the GIF is identical whatever the machine's speed."""
    page = mount(context, shot)
    page.wait_for_timeout(200)
    width = shot.get("width", WIDTH)
    # The scenes are about the header: the GIF stops under it.
    box = page.locator(".header" if shot.get("header_only") else "#root").bounding_box()
    clip = {"x": 0, "y": 0, "width": width + 32, "height": int(box["y"] + box["height"] + 0.999) + 16}
    frames = round(fps * seconds)
    with tempfile.TemporaryDirectory() as frame_dir:
        for i in range(frames):
            page.evaluate(f"(t) => ({PAUSE_ANIMATIONS})(t)", (i * 1000) / fps)
            page.screenshot(path=f"{frame_dir}/f{i:03d}.png", clip=clip)
        page.close()
        out = f"{frame_dir}/{shot['file']}.gif"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-framerate",
                str(fps),
                "-i",
                f"{frame_dir}/f%03d.png",
                "-vf",
                f"scale={clip['width']}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                "-loop",
                "0",
                out,
            ],
            check=True,
        )
        changed = replace_if_changed(out, ROOT / "screenshots" / f"{shot['file']}.gif")
    print(f"screenshots/{shot['file']}.gif" + ("" if changed else " (unchanged)"))


def main():
    out_dir = ROOT / "screenshots"
    out_dir.mkdir(exist_ok=True)
    # Imported here: the file helpers above (and their tests) do not need Playwright.
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        chromium = os.environ.get("CHROMIUM_PATH")
        # --disable-partial-raster: a repaint redraws whole tiles, so an anti-aliased edge never depends on the frames
        # drawn before and the same capture always gives the same pixels.
        browser = p.chromium.launch(executable_path=chromium or None, args=["--disable-partial-raster"])
        context = browser.new_context(
            device_scale_factor=2, viewport={"width": 1000, "height": 2400}, timezone_id="Europe/Paris"
        )
        only = os.environ.get("ONLY")
        for shot in SHOTS:
            if only and only not in shot["file"]:
                continue
            page = mount(context, shot)
            page.wait_for_timeout(300)
            box = page.locator("#root").bounding_box()
            with tempfile.TemporaryDirectory() as tmp:
                fresh = Path(tmp) / f"{shot['file']}.png"
                page.screenshot(
                    path=str(fresh),
                    clip={
                        "x": 0,
                        "y": 0,
                        "width": shot.get("width", WIDTH) + 32,
                        "height": int(box["height"] + 0.999) + 32,
                    },
                    animations="disabled",
                )
                changed = replace_if_changed(fresh, out_dir / f"{shot['file']}.png")
            print(f"screenshots/{shot['file']}.png" + ("" if changed else " (unchanged)"))
            page.close()
        if os.environ.get("NO_GIF"):
            browser.close()
            return
        # Every animation in both themes: the light GIF gets a -dark twin with the exact same setup.
        for theme, suffix in (("light", ""), ("dark", "-dark")):
            for shot in ANIMATIONS:
                if only and only not in shot["file"]:
                    continue
                animate(
                    context, {**shot, "file": f"{shot['file']}{suffix}", "theme": theme}, seconds=shot.get("seconds", 8)
                )
        browser.close()


if __name__ == "__main__":
    main()
