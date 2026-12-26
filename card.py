"""Builds card-dark.svg and card-light.svg from ascii.txt, frames/*.txt and neofetch.json.

Card layout based on https://github.com/jeantimex/neofetch-profile (MIT).
Usage: python card.py [stats.json]   (without a file, stats come from the GitHub API)
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

USER = "danhhuy4624"
ROW, PIPE, LINE = 57, 34, 23
TEXT_FONT, NAME_FONT = 17, 12.5
JITTER_TIME, FLICKER_TIME = 4, 5  # seconds per loop; higher is slower
FPS, FRAME_FONT, FRAME_LINE = 12, 12, 13  # animation speed and text size
THEMES = {
    "dark": dict(bg="#161b22", key="#d8bed8", val="#a5d6ff", sep="#616e7f", text="#c9d1d9", art="#debfff",
                 scan=0.28, flicker=0.10, ghost=0.55, glow=0.55),
    "light": dict(bg="#f6f8fa", key="#7a4a7a", val="#0a3069", sep="#c2cfde", text="#24292f", art="#8250df",
                  scan=0.07, flicker=0.02, ghost=0.30, glow=0),
}


def api(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request("https://api.github.com" + path, headers=headers)) as r:
        return json.load(r)


def fetch_stats():
    user, stars, page = api(f"/users/{USER}"), 0, 1
    while repos := api(f"/users/{USER}/repos?per_page=100&page={page}"):
        stars += sum(r["stargazers_count"] for r in repos)
        page += 1
    return dict(username=user["login"], name=user["name"] or user["login"], created=user["created_at"],
                repos=user["public_repos"], stars=stars, followers=user["followers"], following=user["following"])


def uptime(created):
    start, now = datetime.fromisoformat(created.replace("Z", "+00:00")), datetime.now(timezone.utc)
    months = (now.year - start.year) * 12 + now.month - start.month - (now.day < start.day)
    parts = [(months // 12, "year"), (months % 12, "month")]
    return ", ".join(f"{n} {w}{'s' * (n != 1)}" for n, w in parts)


def span(text, cls=""):
    return f'<tspan class="{cls}">{escape(text)}</tspan>' if cls else escape(text)


def dots(room):
    return span(" " + "." * max(1, room - 2) + " ", "sep")


def title(text):
    return escape(text + " -" + "—" * (ROW - len(text) - 5) + "-—-")


def row(key, value):
    return span(". ", "sep") + span(key, "key") + ":" + dots(ROW - 3 - len(key) - len(value)) + span(value, "val")


def split_row(left, right):
    a = row_part(left, PIPE - 4)
    b = row_part(right, ROW - PIPE - 3)
    return span(". ", "sep") + a + " | " + b


def row_part(item, room):
    key, value = item["key"], item["value"]
    return span(key, "key") + ":" + dots(room - len(key) - len(value)) + span(value, "val")


def fill(node, stats):
    if isinstance(node, dict):
        return {k: fill(v, stats) for k, v in node.items()}
    if isinstance(node, list):
        return [fill(v, stats) for v in node]
    if isinstance(node, str):
        for k, v in stats.items():
            node = node.replace("{{%s}}" % k, str(v))
    return node


# CRT effect, using the jitter and flicker values from the 33salami site's style.css
JITTER = [0.4, 2.8, 0, 0.4, 3.5, 1.6, 0.7, 3.9, 3.9, 2.2, 0.1, 2.4, 2.2, 2.9, 0.5, 1.9, 0.1, 0.1, 3.4, 2.2]
FLICKER = [.28, .35, .24, .91, .18, .84, .66, .68, .27, .85, .96, .09, .20, .72, .53, .37, .71, .70, .70, .36]


def keyframes(name, values, rule):
    steps = " ".join(f"{i * 100 / len(values):g}% {{ {rule % v} }}" for i, v in enumerate(values))
    return f"@keyframes {name} {{ {steps} }}"


def crt(c, height):
    """Returns the CSS, the layers behind the text and the layers on top of it."""
    css = f"""
.red, .blue {{ animation: {JITTER_TIME}s step-end infinite; }}
.red {{ --ink: rgba(255,0,80,{c['ghost']}); transform: translateX(-1px); animation-name: red; }}
.blue {{ --ink: rgba(0,60,255,{c['ghost']}); transform: translateX(1px); animation-name: blue; }}
.flicker {{ opacity: 0; animation: flicker {FLICKER_TIME}s step-end infinite; }}
{keyframes("red", JITTER, "transform: translateX(-%gpx);")}
{keyframes("blue", JITTER, "transform: translateX(%gpx);")}
{keyframes("flicker", FLICKER, "opacity: %g;")}
@media (prefers-reduced-motion: reduce) {{ .red, .blue, .flicker {{ animation: none; }} }}"""
    box = f'width="985" height="{height}" rx="15"'
    glow = f'<use href="#screen" filter="url(#glow)" opacity="{c["glow"]}"/>\n' if c["glow"] else ""
    behind = f"""<defs>
<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect y="2" width="4" height="2" fill="#000" fill-opacity="{c['scan']}"/></pattern>
<filter id="glow"><feGaussianBlur stdDeviation="3"/></filter>
</defs>
{glow}<use class="red" href="#screen"/>
<use class="blue" href="#screen"/>
"""
    front = f"""<rect {box} fill="url(#scan)"/>
<rect class="flicker" {box} fill="#121010" fill-opacity="{c['flicker']}"/>
"""
    return css, behind, front


def animation(frames, top):
    """Stacks every frame in the same place and shows one at a time with CSS."""
    if not frames:
        return "", ""
    total, share = len(frames) / FPS, 100 / len(frames)
    left = 195 - max(len(l) for f in frames for l in f) * FRAME_FONT * 0.575 / 2
    css = f"""
.f {{ visibility: hidden; animation: play {total:.3f}s step-end infinite; }}
@keyframes play {{ 0% {{ visibility: visible; }} {share:.4f}% {{ visibility: hidden; }} }}
@media (prefers-reduced-motion: reduce) {{ .f {{ animation: none; }} .f:first-child {{ visibility: visible; }} }}"""
    groups = []
    for n, frame in enumerate(frames):
        text = "".join(f'<text x="{left:g}" y="{top + i * FRAME_LINE:g}">{escape(l)}</text>'
                       for i, l in enumerate(frame) if l.strip())
        groups.append(f'<g class="f" style="animation-delay:{n / FPS - total:.3f}s">{text}</g>')
    return css, f'<g font-size="{FRAME_FONT}">\n' + "\n".join(groups) + "\n</g>\n"


def render(config, art, frames, c):
    lines = []
    for section in config["sections"]:
        if section.get("title"):
            lines.append(title(section["title"]))
        lines += [row(f["key"], f["value"]) for f in section["fields"]] + [span(". ", "sep")]
    lines.append(title(config["stats"]["title"]))
    lines += [split_row(r["left"], r["right"]) for r in config["stats"]["rows"]]

    height = 30 + (len(lines) - 1) * LINE + 25
    frames_height = max(map(len, frames)) * FRAME_LINE + 25 if frames else 0
    top = (height - frames_height - (len(art) - 1) * 15) / 2 + 4
    css, movie = animation(frames, top)
    crt_css, behind, front = crt(c, height)
    art_top = top + frames_height
    info = "\n".join(f'<text x="385" y="{30 + i * LINE}">{l}</text>' for i, l in enumerate(lines))
    logo = "\n".join(f'<text x="14" y="{art_top + i * 15:g}">{escape(l)}</text>' for i, l in enumerate(art))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="985" height="{height}" viewBox="0 0 985 {height}" font-family="Consolas,Menlo,Monaco,'DejaVu Sans Mono',monospace" font-size="16">
<style>
text, tspan {{ white-space: pre; }}
.key {{ fill: var(--ink, {c['key']}); font-weight: bold; }}
.val {{ fill: var(--ink, {c['val']}); }}
.sep {{ fill: var(--ink, {c['sep']}); }}
.art {{ fill: var(--ink, {c['art']}); }}
.info {{ fill: var(--ink, {c['text']}); }}{css}{crt_css}
</style>
<rect width="985" height="{height}" fill="{c['bg']}" rx="15"/>
{behind}<g id="screen">
<g class="art" font-size="{NAME_FONT}" font-weight="bold" xml:space="preserve">
{movie}{logo}
</g>
<g class="info" font-size="{TEXT_FONT}" xml:space="preserve">
{info}
</g>
</g>
{front}</svg>
"""


if __name__ == "__main__":
    stats = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else fetch_stats()
    stats["uptime"] = uptime(stats.pop("created"))
    config = fill(json.load(open("neofetch.json", encoding="utf-8")), stats)
    art = [l.rstrip() for l in open("ascii.txt", encoding="utf-8").read().rstrip().split("\n")]
    frames = [p.read_text(encoding="utf-8").rstrip().split("\n") for p in sorted(Path("frames").glob("*.txt"))]
    for name, colors in THEMES.items():
        with open(f"card-{name}.svg", "w", encoding="utf-8") as f:
            f.write(render(config, art, frames, colors))
