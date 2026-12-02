# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools>=4.50", "uharfbuzz>=0.40"]
# ///
"""Builds the SVGs the profile README uses: the banner, the section headings and the
link buttons, each in a light and a dark version.

GitHub can't load web fonts into a README, so every piece of text is drawn as outlines
from EB Garamond (display) and Courier Prime (everything else). To change any wording,
edit the constants below and run:

    uv run assets/build.py

Fonts are downloaded from the google/fonts repo on first run and cached in
~/.cache/readme-fonts (or $README_FONT_DIR).
"""

from __future__ import annotations

import os
import urllib.request
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

OUT = Path(__file__).resolve().parent

# ─── Content ──────────────────────────────────────────────────────────────────

NAME = "Arnav Mahadev"
TOP_LEFT = "arnavmaha.dev"
TOP_RIGHT = "EECS @ UC Berkeley"
BOTTOM_LEFT = "Berkeley, CA"
BOTTOM_RIGHT = "Backend · Full-stack · ML"

# Typed out one after another under the name. The first is what shows if the
# animation can't run, or the viewer prefers reduced motion.
TYPED = [
    "software engineer",
    "backend systems & full-stack",
    "ML for soccer analytics & music",
    "soccer, lifting & the next trip",
]

HEADINGS = ["About", "Experience", "Projects", "Toolkit"]

# (file slug, label, filled?)
BUTTONS = [
    ("website", "Website", False),
    ("linkedin", "LinkedIn", False),
    ("email", "Email", False),
    ("resume", "Résumé", True),
]

# ─── Theme ────────────────────────────────────────────────────────────────────
# Monochrome, square corners, no shadows. Greys are the theme's oklch values in hex.

THEMES = {
    "light": {"bg": "#ffffff", "fg": "#000000", "muted": "#404040"},
    "dark": {"bg": "#000000", "fg": "#ffffff", "muted": "#a3a3a3"},
}

TRACKING_TIGHT = -0.035  # em, theme's tracking-tight
TRACKING_WIDEST = 0.09  # em, theme's tracking-widest

FONT_SOURCES = {
    "serif": "ofl/ebgaramond/EBGaramond%5Bwght%5D.ttf",
    "mono": "ofl/courierprime/CourierPrime-Regular.ttf",
    "mono-bold": "ofl/courierprime/CourierPrime-Bold.ttf",
}
SERIF_AXES = {"wght": 500}

# ─── Text to outlines ─────────────────────────────────────────────────────────


def font_path(key: str) -> str:
    folder = Path(os.environ.get("README_FONT_DIR", Path.home() / ".cache" / "readme-fonts"))
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / Path(FONT_SOURCES[key]).name.replace("%5B", "[").replace("%5D", "]")
    if not path.exists():
        url = "https://raw.githubusercontent.com/google/fonts/main/" + FONT_SOURCES[key]
        urllib.request.urlretrieve(url, path)
    return str(path)


_fonts: dict[str, tuple[hb.Font, int]] = {}


def hb_font(key: str) -> tuple[hb.Font, int]:
    if key not in _fonts:
        face = hb.Face(hb.Blob.from_file_path(font_path(key)))
        font = hb.Font(face)
        if key == "serif":
            font.set_variations(SERIF_AXES)
        _fonts[key] = (font, face.upem)
    return _fonts[key]


def num(v: float) -> str:
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


class Glyphs:
    """Draws each glyph once into <defs> so repeated letters can be placed with <use>."""

    def __init__(self) -> None:
        self.ids: dict[tuple, str | None] = {}
        self.defs: list[str] = []

    def ref(self, text: "Text", gid: int) -> str | None:
        key = (text.font_key, text.size, gid)
        if key not in self.ids:
            pen = SVGPathPen(None, ntos=num)
            text.font.draw_glyph_with_pen(gid, TransformPen(pen, (text.scale, 0, 0, -text.scale, 0, 0)))
            d = pen.getCommands()
            self.ids[key] = f"g{len(self.defs)}" if d else None
            if d:
                self.defs.append(f'<path id="{self.ids[key]}" d="{d}"/>')
        return self.ids[key]

    def render(self) -> str:
        return f'<defs>{"".join(self.defs)}</defs>'


class Text:
    """A shaped line of text that can measure itself and draw itself as path data."""

    def __init__(self, text: str, font: str, size: float, tracking: float = 0.0):
        self.font_key, self.size = font, size
        self.font, upem = hb_font(font)
        self.scale = size / upem
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, {"kern": True, "liga": True})
        self.glyphs, x = [], 0.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            self.glyphs.append((info.codepoint, x + pos.x_offset * self.scale, pos.y_offset * self.scale))
            x += pos.x_advance * self.scale + tracking * size
        self.width = x - tracking * size

    def path(self, x0: float, baseline: float) -> str:
        pen = SVGPathPen(None, ntos=num)
        for gid, gx, gy in self.glyphs:
            self.font.draw_glyph_with_pen(gid, TransformPen(pen, (self.scale, 0, 0, -self.scale, x0 + gx, baseline - gy)))
        return pen.getCommands()

    def uses(self, glyphs: Glyphs, x0: float, baseline: float) -> str:
        out = []
        for gid, gx, gy in self.glyphs:
            ref = glyphs.ref(self, gid)
            if ref:
                out.append(f'<use href="#{ref}" x="{num(x0 + gx)}" y="{num(baseline - gy)}"/>')
        return "".join(out)


def svg(width: float, height: float, label: str, body: str, style: str = "") -> str:
    style = f"<style>{style}</style>" if style else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{num(width)}" height="{num(height)}" '
        f'viewBox="0 0 {num(width)} {num(height)}" role="img" aria-label="{label}">'
        f"<title>{label}</title>{style}{body}</svg>\n"
    )


# ─── Banner ───────────────────────────────────────────────────────────────────

W, H = 1200, 400
PAD = 44


def typed_line(c: dict, glyphs: Glyphs, baseline: float, size: float) -> tuple[str, str]:
    """Each phrase is typed, held, then deleted, with a blinking block cursor.

    Courier Prime is monospaced, so a phrase is revealed by widening a clip one
    character at a time. SMIL rather than CSS, since it runs inside an <img>
    everywhere GitHub is viewed.
    """
    type_s, hold_s, delete_s, gap_s = 0.075, 1.9, 0.032, 0.45
    lines = [Text(p, "mono", size) for p in TYPED]
    adv = lines[0].width / len(TYPED[0])

    # Build the timeline. The cycle opens with the first phrase already on screen,
    # so the image looks complete at load, and ends by typing it back in.
    events: list[list[tuple[float, float]]] = [[] for _ in TYPED]
    cursor: list[tuple[float, float]] = []
    t = 0.0
    order = list(range(len(TYPED))) + [0]
    for step, i in enumerate(order):
        n = len(TYPED[i])
        x0 = (W - lines[i].width) / 2
        if step == 0:
            events[i].append((t, n * adv))
            cursor.append((t, x0 + n * adv))
        else:
            for k in range(1, n + 1):
                t += type_s
                events[i].append((t, k * adv))
                cursor.append((t, x0 + k * adv))
            if step == len(order) - 1:
                break
        t += hold_s
        for k in range(n - 1, -1, -1):
            events[i].append((t, k * adv))
            cursor.append((t, x0 + k * adv))
            t += delete_s
        t += gap_s
        nxt = order[step + 1]
        cursor.append((t, (W - lines[nxt].width) / 2))
    total = t + hold_s  # hold the first phrase before the loop restarts

    def anim(attr: str, pts: list[tuple[float, float]], start: float) -> str:
        if not pts or pts[0][0] > 0:
            pts = [(0.0, start)] + pts
        times = ";".join(f"{p[0] / total:.5f}" for p in pts)
        vals = ";".join(num(p[1]) for p in pts)
        return (
            f'<animate attributeName="{attr}" dur="{total:.3f}s" repeatCount="indefinite" '
            f'calcMode="discrete" keyTimes="{times}" values="{vals}"/>'
        )

    top = baseline - size * 0.82
    defs, body = [], []
    for i, line in enumerate(lines):
        x0 = (W - line.width) / 2
        full = len(TYPED[i]) * adv
        defs.append(
            f'<clipPath id="t{i}"><rect x="{num(x0)}" y="{num(top)}" width="{num(full if i == 0 else 0)}" '
            f'height="{num(size * 1.2)}">{anim("width", events[i], 0)}</rect></clipPath>'
        )
        body.append(f'<g clip-path="url(#t{i})">{line.uses(glyphs, x0, baseline)}</g>')

    x_first = (W + lines[0].width) / 2
    cur = (
        f'<rect x="{num(x_first)}" y="{num(baseline - size * 0.62)}" width="{num(adv * 0.9)}" height="{num(size * 0.72)}">'
        f"{anim('x', cursor, x_first)}"
        f'<animate attributeName="opacity" values="1;0" dur="1.06s" calcMode="discrete" repeatCount="indefinite"/></rect>'
    )
    animated = f'<defs>{"".join(defs)}</defs><g class="typing" fill="{c["fg"]}">{"".join(body)}{cur}</g>'
    static = f'<g class="typing-static" fill="{c["fg"]}">{lines[0].uses(glyphs, (W - lines[0].width) / 2, baseline)}</g>'
    return animated, static


def banner(mode: str) -> str:
    c = THEMES[mode]
    g = Glyphs()
    label = Text(TOP_LEFT.upper(), "mono", 17, TRACKING_WIDEST)
    right = Text(TOP_RIGHT.upper(), "mono", 17, TRACKING_WIDEST)
    b_left = Text(BOTTOM_LEFT.upper(), "mono", 17, TRACKING_WIDEST)
    b_right = Text(BOTTOM_RIGHT.upper(), "mono", 17, TRACKING_WIDEST)
    name = Text(NAME, "serif", 140, TRACKING_TIGHT)

    rule_top, rule_bottom = 80, 320
    animated, static = typed_line(c, g, 278, 27)

    body = (
        f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" fill="{c["bg"]}" stroke="{c["fg"]}" stroke-width="2"/>'
        f'<g fill="{c["fg"]}">'
        f"{label.uses(g, PAD, 54)}"
        f"{right.uses(g, W - PAD - right.width, 54)}"
        f'<path d="{name.path((W - name.width) / 2, 220)}"/>'
        f"</g>"
        f'<g fill="{c["muted"]}">'
        f"{b_left.uses(g, PAD, 358)}"
        f"{b_right.uses(g, W - PAD - b_right.width, 358)}"
        f"</g>"
        f'<g stroke="{c["fg"]}" stroke-width="1.5">'
        f'<line x1="{PAD}" y1="{rule_top}" x2="{W - PAD}" y2="{rule_top}"/>'
        f'<line x1="{PAD}" y1="{rule_bottom}" x2="{W - PAD}" y2="{rule_bottom}"/>'
        f"</g>"
        f"{animated}{static}"
    )
    body = g.render() + body
    style = (
        ".typing-static{display:none}"
        "@media (prefers-reduced-motion:reduce){.typing{display:none}.typing-static{display:inline}}"
    )
    return svg(W, H, f"{NAME}, {TOP_RIGHT}", body, style)


# ─── Section headings ─────────────────────────────────────────────────────────


def heading(index: int, title: str, mode: str) -> str:
    c = THEMES[mode]
    w, h, baseline = 1200, 72, 50
    t = Text(title, "serif", 46, -0.015)
    n = Text(f"{index:02d}", "mono", 18, TRACKING_WIDEST)
    rule_y = baseline - 46 * 0.2
    body = (
        f'<path fill="{c["fg"]}" d="{t.path(0, baseline)}"/>'
        f'<path fill="{c["muted"]}" d="{n.path(w - n.width, baseline)}"/>'
        f'<line x1="{num(t.width + 28)}" y1="{num(rule_y)}" x2="{num(w - n.width - 24)}" y2="{num(rule_y)}" '
        f'stroke="{c["fg"]}" stroke-width="1.5"/>'
    )
    return svg(w, h, title, body)


# ─── Link buttons ─────────────────────────────────────────────────────────────


def button(label: str, filled: bool, mode: str) -> str:
    c = THEMES[mode]
    h, pad, arrow, gap = 52, 24, 11, 12
    t = Text(label.upper(), "mono-bold", 17, TRACKING_WIDEST)
    w = pad + t.width + gap + arrow + pad
    ink, paper = (c["bg"], c["fg"]) if filled else (c["fg"], "none")
    baseline = h / 2 + 17 * 0.29
    ax, ay = pad + t.width + gap, h / 2 - arrow / 2 - 1
    # Courier Prime has no arrows, so the ↗ is drawn.
    arrow_d = f"M{num(ax)} {num(ay + arrow)}L{num(ax + arrow)} {num(ay)}M{num(ax + 3)} {num(ay)}H{num(ax + arrow)}V{num(ay + arrow - 3)}"
    body = (
        f'<rect x="1" y="1" width="{num(w - 2)}" height="{h - 2}" fill="{paper}" stroke="{c["fg"]}" stroke-width="2"/>'
        f'<path fill="{ink}" d="{t.path(pad, baseline)}"/>'
        f'<path d="{arrow_d}" fill="none" stroke="{ink}" stroke-width="2" stroke-linecap="square"/>'
    )
    return svg(w, h, label, body)


# ─── Write ────────────────────────────────────────────────────────────────────


def main() -> None:
    files: dict[str, str] = {}
    for mode in THEMES:
        files[f"banner-{mode}.svg"] = banner(mode)
        for i, title in enumerate(HEADINGS, 1):
            files[f"heading-{title.lower()}-{mode}.svg"] = heading(i, title, mode)
        for slug, label, filled in BUTTONS:
            files[f"button-{slug}-{mode}.svg"] = button(label, filled, mode)
    for name, content in files.items():
        (OUT / name).write_text(content)
    print(f"wrote {len(files)} files to {OUT}")


if __name__ == "__main__":
    main()
