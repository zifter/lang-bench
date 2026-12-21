# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow==11.3.0"]
# ///
"""Draws the README cover and the GitHub social preview: assets/cover.png (light) and assets/cover-dark.png.

    uv run assets/build.py

The grid on the right is read from the repository: one row per algorithm folder (NN-name/), one column per
language in langs.json; a filled dot where <algo>/<lang>/solution/ exists, a ring where it does not yet.
Run it again after adding an algorithm, a language or a solution. Colours and fonts follow zifter.dev
(Geist, SIL Open Font License, in assets/fonts/).
"""

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
FONTS = OUT / "fonts"
W, H = 1280, 640  # GitHub social preview: 1280x640, 2:1
SS = 2  # drawn at twice the size, then downsampled: Pillow does not antialias shapes
PAD = 80

THEMES = {
    # bg, panel, ink, muted, line, accent: the light-dark() pairs of zifter.dev's site.css
    "cover.png": ("#f7f7f4", "#efeee9", "#141414", "#6b6b66", "#e2e1db", "#e3241b"),
    "cover-dark.png": ("#0f0f10", "#19191b", "#ededea", "#8f8f8a", "#262628", "#ff3b30"),
}
CLAIM_CHECK = {"07-inflate"}  # checks Anthropic's zlib claim against C libraries; not part of the language comparison
HIGHLIGHT = "rattle"  # the column in the accent colour


def font(name, size):
    return ImageFont.truetype(str(FONTS / f"{name}.ttf"), size * SS)


def matrix():
    """(algorithms, languages, has_solution) from the folders and langs.json."""
    langs = {k: v["name"] for k, v in json.loads((ROOT / "langs.json").read_text()).items() if not k.startswith("_")}
    algos = sorted(p for p in ROOT.iterdir() if p.is_dir() and re.fullmatch(r"\d\d-[a-z0-9-]+", p.name)
                   and p.name not in CLAIM_CHECK)
    has = {(a.name, lang): (a / lang / "solution").is_dir() for a in algos for lang in langs}
    return [a.name for a in algos], langs, has


def render(theme):
    bg, panel, ink, muted, line, acc = theme
    img = Image.new("RGB", (W * SS, H * SS), bg)
    d = ImageDraw.Draw(img)
    S = lambda v: round(v * SS)  # noqa: E731

    d.rectangle((0, 0, S(14), S(H)), fill=acc)  # the accent bar of zifter.dev cards

    mono = font("GeistMono-Regular", 22)
    d.text((S(PAD), S(PAD)), "open benchmark · Apache-2.0", font=mono, fill=muted, anchor="lm")

    # Left: title and pitch
    d.text((S(PAD - 4), S(190)), "lang-bench", font=font("Geist-SemiBold", 92), fill=ink, anchor="ls")
    sub = font("Geist-Regular", 36)
    y = 262
    d.text((S(PAD), S(y)), "Rattle", font=sub, fill=acc, anchor="ls")
    x = S(PAD) + d.textlength("Rattle", font=sub)
    d.text((x, S(y)), " vs C++, Rust,", font=sub, fill=ink, anchor="ls")
    d.text((S(PAD), S(y + 48)), "Go and Python", font=sub, fill=ink, anchor="ls")

    body = font("Geist-Regular", 24)
    lines = (
        "The same algorithms, written the way each",
        "language is written, checked against references",
        "and timed on cloud x86. Then Claude Code",
        "writes every one of them from the same stub.",
    )
    for i, text in enumerate(lines):
        d.text((S(PAD), S(380 + i * 36)), text, font=body, fill=muted, anchor="ls")

    # Right: the algorithms x languages grid
    algos, langs, has = matrix()
    col_w, row_h = 72, min(44, 300 // max(len(algos), 1))
    x0 = W - PAD - col_w * len(langs)
    label_x = x0 - 20
    top = 150
    small = font("GeistMono-Regular", 17)
    for j, (key, name) in enumerate(langs.items()):
        cx = x0 + col_w * j + col_w / 2
        d.text((S(cx), S(top)), name, font=small, fill=acc if key == HIGHLIGHT else muted, anchor="ms")
    hi = list(langs).index(HIGHLIGHT) if HIGHLIGHT in langs else -1
    grid_top = top + 22
    if hi >= 0:  # a soft column behind the highlighted language
        cx = x0 + col_w * hi
        d.rounded_rectangle(
            (S(cx + 6), S(grid_top), S(cx + col_w - 6), S(grid_top + row_h * len(algos) + 4)), radius=S(14), fill=panel
        )
    rule_x = label_x - max(d.textlength(a, font=small) for a in algos) / SS
    for i, algo in enumerate(algos):
        cy = grid_top + row_h * i + row_h / 2 + 2
        if i:
            d.line((S(rule_x), S(cy - row_h / 2), S(W - PAD), S(cy - row_h / 2)), fill=line, width=S(1.5))
        d.text((S(label_x), S(cy)), algo, font=small, fill=ink, anchor="rm")
        for j, key in enumerate(langs):
            cx = x0 + col_w * j + col_w / 2
            colour = acc if key == HIGHLIGHT else ink
            if has[(algo, key)]:
                r = 8
                d.ellipse((S(cx - r), S(cy - r), S(cx + r), S(cy + r)), fill=colour)
            else:
                r = 6
                d.ellipse((S(cx - r), S(cy - r), S(cx + r), S(cy + r)), outline=muted, width=S(2))

    # Footer
    d.line((S(PAD), S(H - 110), S(W - PAD), S(H - 110)), fill=line, width=S(2))
    foot = font("GeistMono-Regular", 22)
    d.text((S(PAD), S(H - 66)), "github.com/zifter/lang-bench", font=foot, fill=ink, anchor="lm")
    d.text((S(W - PAD), S(H - 66)), "● solution   ○ in progress", font=foot, fill=muted, anchor="rm")
    return img.resize((W, H), Image.LANCZOS)


def main():
    for name, theme in THEMES.items():
        render(theme).save(OUT / name, optimize=True)
        print(OUT.relative_to(ROOT) / name)


if __name__ == "__main__":
    main()
