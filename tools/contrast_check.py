#!/usr/bin/env python3
"""Check the colours in the designs for contrast, and the banner disc's path against the text.

    python3 tools/contrast_check.py          # a summary, and every pair below its bar
    python3 tools/contrast_check.py --all    # every pair

The colour values were read back from the Figma file on 13 December 2026, after the cozy
colour pass. If a variable changes in Figma, change it here and run this again.

The bars are the WCAG 2.2 ones: 4.5 to 1 for text, 3 to 1 for the edge of a control and for
an icon or a dot that carries a state. Every colour here is also used on type smaller than
24 pixels somewhere, so text is held to 4.5 throughout, large or not.

What this cannot see: grain, the blur at the edge of a shape, and anything in motion. The
second half of the file reasons about motion from the keyframes instead. Nobody has watched
the banners play.

It needs Python 3.9 or later and nothing else. It exits with 1 if anything is below its bar.
"""
import math
import sys

# ---------------------------------------------------------------- colour roles

DARK = {
    "bg/page": "#14110E", "bg/surface": "#1D1915", "bg/subtle": "#27221D",
    "border/control": "#766B60",
    "text/primary": "#F7F2EA", "text/reading": "#DAD2C8", "text/secondary": "#BDB3A8",
    "text/tertiary": "#948A80", "text/accent": "#F5B94E",
    "icon/accent": "#F5B94E", "border/accent": "#F5B94E",
}
LIGHT = {
    "bg/page": "#FCF9F3", "bg/surface": "#F6F0E7", "bg/subtle": "#EEE6DA",
    "border/control": "#8A7F74",
    "text/primary": "#14110E", "text/reading": "#27221D", "text/secondary": "#5A5048",
    "text/tertiary": "#6E645A", "text/accent": "#8F5C09",
    "icon/accent": "#8F5C09", "border/accent": "#8F5C09",
}

# One colour per program: (value in Dark, value in Light)
PROGRAM = {
    "plum": ("#D4A9CC", "#7B4A74"), "sage": ("#A8C3A0", "#4B6E48"),
    "dusk": ("#9FB7D4", "#3F5F86"), "terracotta": ("#E8A47E", "#9E502C"),
    "rose": ("#E8A6A1", "#A04E50"), "spruce": ("#8FC2B6", "#2D6C62"),
    "caramel": ("#D9B07A", "#80592A"), "olive": ("#BFBC7E", "#66631F"),
}
WASH = ("#4A3052", "#D9BFD6")          # color/program/plum-wash, behind the banner glass

# Paint styles. These are fixed colours, the same in both themes.
TONE = {   # avatar discs, with initials in text/on-art
    "brick": "#8E4638", "sage": "#4B6E48", "plum": "#7B4A74", "olive": "#66631F",
    "rose": "#A04E50", "dusk": "#3F5F86", "spruce": "#2D6C62", "heather": "#6C6690",
    "terracotta": "#A3532E", "caramel": "#80592A",
}
COVER = {  # video surfaces, with controls and captions in text/on-art
    "brick": "#3F221C", "sage": "#26382A", "plum": "#3B2A40", "olive": "#33321A",
    "rose": "#4A2628", "dusk": "#243449", "spruce": "#1D3B37", "heather": "#2C2A3A",
    "terracotta": "#4A2A1C", "caramel": "#40301C",
}
ON_ART = "#F7F2EA"                      # text/on-art: the same light value in both themes
AMBER = "#F5B94E"                       # lamp/500: color/bg/action in both themes
INK = "#14110E"                         # ink/950: text/on-action in both themes

GLASS = {"dark": ("#0D0A08", 0.50), "light": ("#FCF8F2", 0.55)}   # color/bg/glass-pane
SHEEN = 0.10                            # the Sheen layer at its strongest: 10% white
DISC_REST, DISC_PEAK = 0.75, 0.90       # layer opacity of the banner disc, from its keyframes


def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_colour):
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def over(top, bottom, alpha):
    """The colour of `top` at `alpha` laid over `bottom`."""
    t, b = top.lstrip("#"), bottom.lstrip("#")
    mixed = [round(int(t[i:i + 2], 16) * alpha + int(b[i:i + 2], 16) * (1 - alpha)) for i in (0, 2, 4)]
    return "#%02X%02X%02X" % tuple(mixed)


def behind_glass(theme, disc_opacity=0.0, sheen=0.0):
    """What text on a banner sits on: the wash, the disc over it, the glass tint, the sheen."""
    wash = WASH[0] if theme == "dark" else WASH[1]
    tint, alpha = GLASS[theme]
    colour = over(tint, over(AMBER, wash, disc_opacity), alpha)
    return over("#FFFFFF", colour, sheen) if sheen else colour


# ---------------------------------------------------------------- contrast pairs

rows = []       # (group, what, foreground, background, ratio, bar)
notes = []      # pairs that are reported and not counted, with the reason


def add(group, what, fg, bg, bar):
    rows.append((group, what, fg, bg, contrast(fg, bg), bar))


for theme, role in (("dark", DARK), ("light", LIGHT)):
    for bg in ("bg/page", "bg/surface", "bg/subtle"):
        for fg in ("text/primary", "text/reading", "text/secondary", "text/tertiary", "text/accent"):
            add(theme, f"{fg} on {bg}", role[fg], role[bg], 4.5)
        add(theme, f"border/control on {bg}", role["border/control"], role[bg], 3.0)
        add(theme, f"icon/accent on {bg} (days checked in, the tick on a chosen option)",
            role["icon/accent"], role[bg], 3.0)
        for name, pair in PROGRAM.items():
            add(theme, f"program/{name} on {bg}", pair[0 if theme == "dark" else 1], role[bg], 4.5)
    add(theme, "border/accent on bg/page (outline of a chosen option)", role["border/accent"], role["bg/page"], 3.0)
    add(theme, "text/on-action on bg/action (amber tags and buttons)", INK, AMBER, 4.5)

add("dark", "text/on-inverse on bg/inverse (cream button)", DARK["bg/page"], DARK["text/primary"], 4.5)
add("light", "text/on-inverse on bg/inverse (ink button)", LIGHT["bg/page"], LIGHT["text/primary"], 4.5)

for name, colour in TONE.items():
    add("avatar", f"initials (text/on-art) on tone {name}", ON_ART, colour, 4.5)
for name, colour in COVER.items():
    add("video", f"text/on-art on cover {name}", ON_ART, colour, 4.5)

for theme, role in (("dark", DARK), ("light", LIGHT)):
    plain = behind_glass(theme)
    veiled = behind_glass(theme, sheen=SHEEN)
    add("banner", f"{theme}: text/primary through the glass, on the wash {plain}", role["text/primary"], plain, 4.5)
    add("banner", f"{theme}: text/secondary through the glass, on the wash {plain}", role["text/secondary"], plain, 4.5)
    add("banner", f"{theme}: text/secondary there, under the sheen at its strongest {veiled}",
        role["text/secondary"], veiled, 4.5)
    peak = behind_glass(theme, DISC_PEAK, SHEEN)
    add("banner", f"{theme}: text/primary over the disc at its brightest, under the sheen {peak}",
        role["text/primary"], peak, 4.5)
    notes.append((f"{theme}: text/secondary over the disc at its brightest, under the sheen {peak}",
                  contrast(role["text/secondary"], peak),
                  "not counted: the path check below keeps the disc away from small text"))

# ---------------------------------------------------------------- the disc's path

BLUR = 36   # the glass blurs what is behind it by this much, so a shape's edge spreads about this far

# Measured in the Figma file on 13 December 2026, in pixels from the banner's top-left corner.
# disc: (left, top, diameter). travel: how far it moves at the middle of its ten-second loop.
# text: (what, left, top, right, bottom) for every text layer that sits straight on the glass
# and is smaller than 24 pixels. Text on a button, a tag, a tab or the card has its own fill.
BANNERS = {
    "Home banner, 1440 by 760": {
        "disc": (676, -133, 722), "travel": (-48, 36), "old_travel": (-260, 70),
        "text": [
            ("wordmark", 69, 30, 181, 45), ("Home", 226, 32, 267, 43), ("Programs", 297, 32, 363, 46),
            ("Creators", 393, 32, 451, 43), ("Live", 481, 32, 507, 43), ("Community", 538, 32, 619, 46),
            ("7 sessions on sleep", 102, 229, 223, 242), ("the two-line description", 49, 530, 552, 573),
            ("creator name", 97, 614, 184, 628), ("creator credential", 222, 615, 421, 625),
        ],
    },
    "Creator page banner, 1440 by 640": {
        "disc": (650, 30, 280), "travel": (-16, 14), "old_travel": None,
        "text": [
            ("wordmark", 69, 30, 181, 45), ("Home", 226, 32, 266, 43), ("Programs", 297, 32, 363, 46),
            ("Creators", 393, 32, 453, 43), ("Live", 483, 32, 509, 43), ("Community", 540, 32, 621, 46),
            ("credential line", 225, 491, 584, 506), ("followers line", 224, 529, 442, 542),
            ("left edge of the text in the card", 978, 178, 1344, 343),
        ],
    },
}


def gap(disc, shift, box):
    """Distance in pixels from the disc's edge to a text box. Negative means the disc is behind it."""
    left, top, diameter = disc
    r = diameter / 2
    cx, cy = left + r + shift[0], top + r + shift[1]
    _, x0, y0, x1, y1 = box
    dx = max(x0 - cx, 0, cx - x1)
    dy = max(y0 - cy, 0, cy - y1)
    return math.hypot(dx, dy) - r


def closest(disc, travel, box, steps=50):
    """The smallest gap anywhere along the straight path from rest to the far end of the travel."""
    return min(gap(disc, (travel[0] * i / steps, travel[1] * i / steps), box) for i in range(steps + 1))


path_rows = []
for banner, m in BANNERS.items():
    for box in m["text"]:
        now = closest(m["disc"], m["travel"], box)
        before = closest(m["disc"], m["old_travel"], box) if m["old_travel"] else None
        path_rows.append((banner, box[0], now, before))


# ---------------------------------------------------------------- report

def main():
    show_all = "--all" in sys.argv
    width = max(len(r[1]) for r in rows)
    failed = [r for r in rows if r[4] < r[5]]
    if show_all:
        for group, what, fg, bg, ratio, bar in rows:
            print(f"{group:7} {what:{width}}  {fg} on {bg}  {ratio:5.2f}  bar {bar}  {'ok' if ratio >= bar else 'BELOW'}")
        print()
    print(f"{len(rows)} colour pairs checked, {len(failed)} below the bar.")
    for group, what, fg, bg, ratio, bar in failed:
        print(f"  BELOW  {group:7} {what}  {fg} on {bg}  {ratio:.2f}, bar {bar}")
    tight = sorted((r for r in rows if r[5] <= r[4] < r[5] + 0.25), key=lambda r: r[4] - r[5])
    if tight:
        print("Closest to the bar:")
        for group, what, fg, bg, ratio, bar in tight:
            print(f"  {group:7} {what}  {ratio:.2f}, bar {bar}")
    print()
    print("Reported, not counted:")
    for what, ratio, why in notes:
        print(f"  {what}  {ratio:.2f}  ({why})")
    print()
    print(f"The banner disc against small text on the glass. A gap under {BLUR} pixels means the blurred edge reaches the text.")
    path_failed = [r for r in path_rows if r[2] < BLUR]
    for banner, what, now, before in path_rows:
        was = "" if before is None else f"   (on the path used until 13 December: {before:6.0f})"
        if show_all or now < BLUR or (before is not None and before < BLUR):
            print(f"  {banner}: {what:34} closest gap {now:6.0f} px{was}")
    print(f"{len(path_rows)} text layers checked against the disc's path, {len(path_failed)} within reach of it.")
    return 1 if failed or path_failed else 0


if __name__ == "__main__":
    try:
        code = main()
        sys.stdout.flush()
    except BrokenPipeError:      # the reader closed early, as `| head` does
        import os
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        code = 0
    sys.exit(code)
