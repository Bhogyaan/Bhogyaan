#!/usr/bin/env python3
from __future__ import annotations

import base64
import html
import io
import json
import math
import os
import random
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profile"
CARDS = PROFILE / "cards"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
STATIC = os.getenv("STATIC", "0") == "1"
TOKEN = os.getenv("GITHUB_TOKEN", "")
USER = CFG["github"]["username"]
P = CFG["profile"]

COL = {
    "bg": "#0F1012", "border": "#26292E", "panel": "#17191D",
    "panel2": "#202226", "text": "#F3EEE6", "muted": "#A29C94",
    "orange": "#FF8A3D", "butter": "#FFD45C", "sage": "#8FD694",
    "blush": "#FF9EB1",
}
HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]
MONO = "M"
BODY = "B"
ICON_DATA: dict[str, dict[str, str]] = {}
FONT_BYTES: dict[str, bytes] = {}
FONT_METRICS: dict[str, tuple[dict[int, str], dict[str, int], int]] = {}
SAMPLE = False


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def text(x: float, y: float, value: object, size: float = 14, color: str | None = None,
         weight: int = 500, family: str = BODY, extra: str = "") -> str:
    if family == BODY:
        weight = 800 if weight >= 800 else 700 if weight >= 600 else 500
    return (f'<text x="{x:g}" y="{y:g}" fill="{color or COL["text"]}" '
            f'font-size="{size:g}" font-weight="{weight}" font-family="{family}" '
            f'{extra}>{esc(value)}</text>')


def rect(x: float, y: float, w: float, h: float, fill: str | None = None,
         radius: float = 16, stroke: str | None = None, sw: float = 1) -> str:
    return (f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{radius:g}" '
            f'fill="{fill or COL["panel"]}" stroke="{stroke or COL["border"]}" '
            f'stroke-width="{sw:g}"/>')


def line(x1: float, y1: float, x2: float, y2: float, color: str = COL["border"],
         width: float = 1, extra: str = "") -> str:
    return f'<path d="M{x1:g} {y1:g}L{x2:g} {y2:g}" fill="none" stroke="{color}" stroke-width="{width:g}" {extra}/>'


def icon(key: str, x: float, y: float, size: float, color: str | None = None, dark_bg: bool = False) -> str:
    record = ICON_DATA.get(key)
    if not record:
        initials = "".join(part[0] for part in key.split("-") if part)[:2].upper() or "•"
        return text(x + size / 2, y + size * .72, initials, size * .5, color or COL["muted"],
                    700, MONO, 'text-anchor="middle"')
    fill = color or (lighten(record["hex"]) if dark_bg else darken(record["hex"]))
    return (f'<svg x="{x:g}" y="{y:g}" width="{size:g}" height="{size:g}" viewBox="0 0 24 24" '
            f'aria-label="{esc(record["title"])}"><path fill="{fill}" d="{record["path"]}"/></svg>')


def lighten(hexcolor: str) -> str:
    h = hexcolor.lstrip("#")
    rgb = [int(h[i:i+2], 16) for i in (0, 2, 4)]
    if max(rgb) < 95:
        return "#F3EEE6"
    return "#" + h


def wrap_text(value: str, max_width: float, size: float, key: str, max_lines: int = 2) -> list[str]:
    words = value.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if not current or width_for(candidate, size, key) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) >= max_lines:
                break
    if current and len(lines) < max_lines:
        lines.append(current)
    if len(lines) == max_lines and words:
        last = lines[-1]
        while width_for(last, size, key) > max_width and len(last) > 3:
            last = last[:-2].rstrip() + "…"
        lines[-1] = last
    return lines


def defs() -> str:
    return f'''<defs>
<linearGradient id="wash" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{COL["orange"]}" stop-opacity=".10"/><stop offset="1" stop-color="{COL["sage"]}" stop-opacity=".025"/></linearGradient>
<linearGradient id="cream" x1="0" y1="0" x2=".8" y2="1"><stop stop-color="#FFFDF8"/><stop offset=".55" stop-color="#DCD3C6"/><stop offset="1" stop-color="#9B9184"/></linearGradient>
<radialGradient id="creamBall" cx="35%" cy="30%" r="70%"><stop offset="0%" stop-color="#FFFFFF"/><stop offset="55%" stop-color="#EAE3D7"/><stop offset="85%" stop-color="#B7AD9E"/><stop offset="100%" stop-color="#8A8073"/></radialGradient>
<linearGradient id="goldMetal" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#805019"/><stop offset=".22" stop-color="#FFE997"/><stop offset=".5" stop-color="#BA7B22"/><stop offset=".74" stop-color="#FFF0A9"/><stop offset="1" stop-color="#704112"/></linearGradient>
<linearGradient id="ringGradient" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#FF8A3D"/><stop offset=".48" stop-color="#FFD45C"/><stop offset="1" stop-color="#8FD694"/></linearGradient>
<linearGradient id="silverMetal" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#52565A"/><stop offset=".28" stop-color="#F0EEE8"/><stop offset=".55" stop-color="#9EA1A0"/><stop offset=".8" stop-color="#F8F5ED"/><stop offset="1" stop-color="#606468"/></linearGradient>
<linearGradient id="bronzeMetal" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#693A26"/><stop offset=".28" stop-color="#F1AD74"/><stop offset=".55" stop-color="#A65E37"/><stop offset=".8" stop-color="#F4BE89"/><stop offset="1" stop-color="#713C26"/></linearGradient>
<linearGradient id="shine"><stop stop-color="#FFF" stop-opacity="0"/><stop offset=".5" stop-color="#FFF" stop-opacity=".45"/><stop offset="1" stop-color="#FFF" stop-opacity="0"/></linearGradient>
<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M32 0H0V32" fill="none" stroke="{COL["border"]}" stroke-width=".6"/></pattern>
<style>
.float{{animation:float 5s ease-in-out infinite}}.pulse{{animation:pulse 2.4s ease-in-out infinite}}.spin{{transform-box:fill-box;transform-origin:center;animation:spin 18s linear infinite}}.shine-sweep{{animation:shine 4s ease-in-out infinite}}
.typing{{animation:typing 1s steps(2,end) infinite}}.appear{{opacity:0;animation:appear 22s linear infinite}}
@keyframes float{{50%{{transform:translateY(-5px)}}}}@keyframes pulse{{50%{{opacity:.45}}}}@keyframes spin{{to{{transform:rotate(360deg)}}}}
@keyframes shine{{0%,35%{{transform:translateX(-150%)}}70%,100%{{transform:translateX(150%)}}}}@keyframes typing{{50%{{opacity:.25}}}}
@keyframes appear{{0%,4%{{opacity:0;transform:translateY(7px)}}6%,11%{{opacity:1;transform:translateY(0)}}13%,100%{{opacity:0}}}}
@media(prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important;scroll-behavior:auto!important}}.smil-motion{{display:none!important}}.still-motion{{display:inline!important}}.avatar-tile{{display:none!important}}.avatar-photo{{opacity:1!important}}.stat-value{{opacity:1!important}}.role-line{{opacity:0!important}}.role-3{{opacity:1!important}}.rank{{opacity:0!important}}.rank-0{{opacity:1!important}}}}
.still-motion{{display:none}}
</style></defs>'''


def base(width: int, height: int, title: str, subtitle: str, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">'
            f'<title id="title">{esc(title)}</title><desc id="desc">{esc(subtitle)}</desc>{defs()}'
            f'{rect(0, 0, width, height, COL["bg"], 18, COL["border"])}'
            f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="17" fill="url(#grid)" opacity=".42"/>'
            f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="17" fill="url(#wash)"/>'
            f'{body}</svg>')


def section_heading(label: str, subtitle: str, width: int = 1280) -> str:
    return (text(34, 39, label.upper(), 11, COL["orange"], 700, MONO, 'letter-spacing="1.6"')
            + text(34, 68, subtitle, 22, COL["text"], 700)
            + text(width - 34, 40, "BHOGYAAN / PROFILE", 9, COL["muted"], 500, MONO, 'text-anchor="end"'))


def request_json(url: str, headers: dict[str, str] | None = None, data: bytes | None = None) -> object:
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.loads(response.read())


def sample_metrics() -> dict[str, object]:
    today = date.today()
    rng = random.Random(93815)
    days = []
    for offset in range(370, -1, -1):
        day = today - timedelta(days=offset)
        count = max(0, int(rng.random() * 5 - 2))
        if day.weekday() < 5 and rng.random() > .39:
            count += rng.randrange(1, 7)
        days.append({"date": day.isoformat(), "contributionCount": count})
    return {
        "repositories": 18, "stars": 1, "followers": 0, "contributions": 1173,
        "commits": 246, "pull_requests": 18, "issues": 5, "contributed_to": 9,
        "created_at": "2024-01-01T00:00:00Z", "days": days,
        "languages": [
            {"name": "JavaScript", "bytes": 482000, "color": "#F7DF1E"},
            {"name": "TypeScript", "bytes": 241000, "color": "#3178C6"},
            {"name": "CSS", "bytes": 118000, "color": "#563D7C"},
            {"name": "HTML", "bytes": 76000, "color": "#E34C26"},
            {"name": "Python", "bytes": 49000, "color": "#3572A5"},
        ],
        "achievements": ["Pull Shark", "Quickdraw", "YOLO", "Pair Extraordinaire"],
        "tiers": {}, "avatar": None, "source": "SAMPLE DATA — replace with live token-backed data",
        "contribution_total": 1173,
    }


def metrics() -> dict[str, object]:
    global SAMPLE
    data = sample_metrics()
    if STATIC:
        SAMPLE = True
        return data
    if TOKEN:
        query = """query($login:String!){
          user(login:$login){
            createdAt followers{totalCount}
            repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC){
              totalCount nodes{stargazerCount languages(first:20,orderBy:{field:SIZE,direction:DESC}){
                edges{size node{name color}}}
              }
            }
            repositoriesContributedTo(first:1,contributionTypes:[COMMIT,PULL_REQUEST,ISSUE]){totalCount}
            contributionsCollection{
              totalCommitContributions totalPullRequestContributions totalIssueContributions
              totalRepositoriesWithContributedCommits
              contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}
            }
            issues(first:1,filterBy:{createdBy:$login}){totalCount}
          }
          pullRequests:search(query:"author:Bhogyaan type:pr",type:ISSUE,first:1){issueCount}
        }"""
        query = query.replace("author:Bhogyaan", "author:" + USER)
        headers = {"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json",
                   "User-Agent": "Bhogyaan-profile-cards"}
        try:
            result = request_json("https://api.github.com/graphql", headers,
                                  json.dumps({"query": query, "variables": {"login": USER}}).encode())
            if result.get("errors"):
                raise RuntimeError("GraphQL returned errors: " + "; ".join(e["message"] for e in result["errors"]))
            user = result["data"]["user"]
            repos = user["repositories"]["nodes"]
            coll = user["contributionsCollection"]
            calendar = coll["contributionCalendar"]
            langs: dict[str, dict[str, object]] = {}
            for repo in repos:
                for edge in repo["languages"]["edges"]:
                    lang = edge["node"]["name"]
                    entry = langs.setdefault(lang, {"name": lang, "bytes": 0, "color": edge["node"].get("color")})
                    entry["bytes"] = int(entry["bytes"]) + edge["size"]
            data.update({
                "repositories": user["repositories"]["totalCount"],
                "stars": sum(repo["stargazerCount"] for repo in repos),
                "followers": user["followers"]["totalCount"],
                "contributions": calendar["totalContributions"],
                "contribution_total": calendar["totalContributions"],
                "commits": coll["totalCommitContributions"],
                "pull_requests": result["data"]["pullRequests"]["issueCount"],
                "issues": user["issues"]["totalCount"],
                "contributed_to": user["repositoriesContributedTo"]["totalCount"],
                "created_at": user["createdAt"],
                "days": [day for week in calendar["weeks"] for day in week["contributionDays"]],
                "languages": sorted(langs.values(), key=lambda item: int(item["bytes"]), reverse=True),
                "source": "GitHub GraphQL API",
            })
            SAMPLE = False
            return data
        except (urllib.error.URLError, TimeoutError, KeyError, TypeError, RuntimeError, json.JSONDecodeError) as exc:
            print(f"GitHub GraphQL unavailable; using labelled sample data: {exc}", file=sys.stderr)
    else:
        print("GITHUB_TOKEN is unset; using labelled sample data.", file=sys.stderr)
    SAMPLE = True
    return data


KNOWN_ACHIEVEMENTS = {
    "pull shark", "quickdraw", "yolo", "pair extraordinaire", "starstruck",
    "galaxy brain", "heart on your sleeve", "open sourcerer", "public sponsor",
    "arctic code vault contributor", "mars 2020 contributor",
}


class AchievementParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.names: set[str] = set()
        self.tiers: dict[str, str] = {}
        self.last_name: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): (value or "") for key, value in attrs}
        for key in ("alt", "aria-label", "title"):
            value = values.get(key, "").strip()
            match = re.search(r"^(?:Achievement:\s*)?([A-Za-z0-9][A-Za-z0-9 ]+?)(?:\s+x([2-9]))?$", value, re.I)
            if match:
                name = match.group(1).strip()
                if value.lower().startswith("achievement:") or name.lower() in KNOWN_ACHIEVEMENTS:
                    self.names.add(name)
                    self.last_name = name
                    if match.group(2):
                        self.tiers[name] = "x" + match.group(2)

    def handle_data(self, data: str) -> None:
        value = " ".join(data.split())
        if value:
            tier = re.fullmatch(r"x([2-9])", value, re.I)
            if tier and self.last_name:
                self.tiers[self.last_name] = "x" + tier.group(1)


def scrape_achievements(data: dict[str, object]) -> None:
    if STATIC:
        return
    try:
        req = urllib.request.Request(f"https://github.com/{urllib.parse.quote(USER)}?tab=achievements",
                                     headers={"User-Agent": "Mozilla/5.0 (compatible; ProfileCards/1.0)"})
        with urllib.request.urlopen(req, timeout=20) as response:
            parser = AchievementParser()
            parser.feed(response.read().decode("utf-8", "replace"))
        parsed = sorted(parser.names)
        if parsed:
            data["achievements"] = parsed
            data["tiers"] = parser.tiers
            data["achievement_source"] = "GitHub achievements page"
            return
        print("GitHub achievements page contained no parseable badges; using labelled samples.", file=sys.stderr)
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"Achievements unavailable; using labelled samples: {exc}", file=sys.stderr)
    data["achievement_source"] = "SAMPLE ACHIEVEMENTS"


def load_avatar() -> tuple[str | None, list[str], str]:
    if STATIC:
        return None, ["#FF8A3D", "#FFD45C", "#8FD694", "#FF9EB1"], "SAMPLE AVATAR"
    try:
        req = urllib.request.Request(f"https://avatars.githubusercontent.com/{urllib.parse.quote(USER)}?size=256",
                                     headers={"User-Agent": "Bhogyaan-profile-cards"})
        with urllib.request.urlopen(req, timeout=20) as response:
            raw = response.read()
        from PIL import Image
        image = Image.open(io.BytesIO(raw)).convert("RGB")
        image.thumbnail((220, 220))
        thumb = Image.new("RGB", (220, 220), "#26292E")
        thumb.paste(image, ((220 - image.width) // 2, (220 - image.height) // 2))
        colors: list[str] = []
        for y in range(21):
            for x in range(22):
                r, g, b = thumb.getpixel((int((x + .5) * 10), int((y + .5) * 10)))
                colors.append(f"#{r:02X}{g:02X}{b:02X}")
        encoded_image = io.BytesIO()
        image.save(encoded_image, format="PNG")
        return "data:image/png;base64," + base64.b64encode(encoded_image.getvalue()).decode("ascii"), colors, "GITHUB AVATAR"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        print(f"Avatar unavailable; using labelled sample avatar: {exc}", file=sys.stderr)
        return None, ["#FF8A3D", "#FFD45C", "#8FD694", "#FF9EB1"], "SAMPLE AVATAR"


def load_icon_data() -> None:
    global ICON_DATA
    path = PROFILE / "icons.json"
    if path.exists():
        ICON_DATA = json.loads(path.read_text(encoding="utf-8"))


def get_fonts() -> None:
    try:
        from fontTools.ttLib import TTFont
    except ImportError as exc:
        raise RuntimeError("fonttools is required; run `pip install fonttools pillow`.") from exc
    cache = Path(tempfile.gettempdir()) / "bhogyaan-profile-fonts"
    cache.mkdir(parents=True, exist_ok=True)
    urls = {
        "B500": "https://unpkg.com/@fontsource/bricolage-grotesque@5.2.6/files/bricolage-grotesque-latin-500-normal.woff",
        "B700": "https://unpkg.com/@fontsource/bricolage-grotesque@5.2.6/files/bricolage-grotesque-latin-700-normal.woff",
        "B800": "https://unpkg.com/@fontsource/bricolage-grotesque@5.2.6/files/bricolage-grotesque-latin-800-normal.woff",
        "M400": "https://unpkg.com/@fontsource/fragment-mono@5.2.6/files/fragment-mono-latin-400-normal.woff",
    }
    for key, url in urls.items():
        file = cache / f"{key}.woff"
        if not file.exists():
            request = urllib.request.Request(url, headers={"User-Agent": "Bhogyaan-profile-cards"})
            with urllib.request.urlopen(request, timeout=30) as response:
                file.write_bytes(response.read())
        raw = file.read_bytes()
        font = TTFont(io.BytesIO(raw))
        cmap = font.getBestCmap()
        hmtx = font["hmtx"].metrics
        units = font["head"].unitsPerEm
        FONT_METRICS[key] = (cmap, hmtx, units)
        FONT_BYTES[key] = raw


def width_for(value: str, size: float, key: str) -> float:
    key = "M400" if key == MONO else "B500" if key == BODY else key
    cmap, hmtx, units = FONT_METRICS[key]
    total = 0
    for char in value:
        glyph = cmap.get(ord(char))
        if glyph is None:
            raise ValueError(f"{key} does not contain required profile character U+{ord(char):04X} ({char!r}).")
        total += hmtx[glyph][0]
    return total * size / units


TEXT_RE = re.compile(r'<text\b([^>]*)>(.*?)</text>', re.S)


def build_font_face(key: str, chars: set[str]) -> str:
    from fontTools import subset
    from fontTools.ttLib import TTFont
    font = TTFont(io.BytesIO(FONT_BYTES[key]))
    options = subset.Options()
    options.recalc_average_width = True
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(text="".join(sorted(chars)))
    subsetter.subset(font)
    font.flavor = "woff"
    output = io.BytesIO()
    font.save(output)
    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    weight = key[1:]
    family = MONO if key == "M400" else BODY
    return (f'@font-face{{font-family:"{family}";font-style:normal;font-weight:{weight};'
            f'src:url(data:font/woff;base64,{encoded}) format("woff")}}')


def finish_svg(svg: str) -> str:
    nodes = list(TEXT_RE.finditer(svg))
    chars: dict[str, set[str]] = {"B500": set(), "B700": set(), "B800": set(), "M400": set()}
    replaced: list[str] = []
    cursor = 0
    for match in nodes:
        attrs, raw_text = match.group(1), match.group(2)
        value = html.unescape(re.sub(r"<[^>]+>", "", raw_text))
        family_match = re.search(r'font-family="([BM])"', attrs)
        weight_match = re.search(r'font-weight="(\d+)"', attrs)
        family = family_match.group(1) if family_match else BODY
        weight = weight_match.group(1) if weight_match else "500"
        key = "M400" if family == MONO else "B" + weight
        if key not in chars:
            key = "B500"
        chars[key].update(value)
        measured = width_for(value, float(re.search(r'font-size="([\d.]+)"', attrs).group(1)), key)
        new_attrs = attrs + f' textLength="{measured:.3f}" lengthAdjust="spacingAndGlyphs"'
        replaced.append(svg[cursor:match.start()] + f"<text{new_attrs}>{raw_text}</text>")
        cursor = match.end()
    replaced.append(svg[cursor:])
    rendered = "".join(replaced)
    faces = "".join(build_font_face(key, charset) for key, charset in chars.items() if charset)
    css = (".static-mode .avatar-photo{opacity:1}.static-mode .avatar-tile{display:none}"
           ".static-mode .role-line{opacity:0!important}.static-mode .role-3{opacity:1!important}"
           ".static-mode .rank{opacity:0!important}.static-mode .rank-0{opacity:1!important}.static-mode .stat-value{opacity:1!important}"
           ".static-mode .still-motion{display:inline!important}.static-mode .smil-motion{display:none!important}"
           ".static-mode *{animation:none!important;transition:none!important}")
    rendered = rendered.replace("</style>", faces + css + "</style>", 1)
    if STATIC:
        rendered = re.sub(r"<animate(?:Motion|Transform)?\b[^>]*/>", "", rendered)
        rendered = rendered.replace("<svg ", '<svg class="static-mode" ', 1)
    ET.fromstring(rendered)
    return rendered


def save_card(name: str, svg: str) -> None:
    (CARDS / name).write_text(finish_svg(svg), encoding="utf-8")


def role_lines() -> list[str]:
    return [
        P.get("headline", "Software Engineer"),
        P.get("designation", "Associate Software Engineer"),
        "Frontend & Product Engineering",
        "Creative Web Experiences",
    ]


def hero(g: dict[str, object], avatar: str | None, colors: list[str], avatar_label: str) -> str:
    b = section_heading("01 / profile", "A little context before the code.", 1280)
    cx, cy = 250, 300
    b += f'<defs><clipPath id="avatarClip"><circle cx="{cx}" cy="{cy}" r="104"/></clipPath></defs>'
    b += f'<circle cx="{cx}" cy="{cy}" r="126" fill="none" stroke="{COL["border"]}" stroke-width="1" stroke-dasharray="2 7"/>'
    b += f'<circle cx="{cx}" cy="{cy}" r="117" fill="none" stroke="url(#ringGradient)" stroke-width="2.5" stroke-dasharray="92 35 42 23" class="spin"/>'
    b += f'<circle cx="{cx}" cy="{cy}" r="111" fill="none" stroke="{COL["butter"]}" stroke-width="1" stroke-dasharray="7 8" class="spin"/>'
    days = list(g["days"])[-364:]
    while len(days) < 364:
        days.insert(0, {"contributionCount": 0})
    max_count = max((int(day.get("contributionCount", 0)) for day in days), default=1) or 1
    for i in range(52):
        angle = math.radians(i * 360 / 52 - 90)
        x1, y1 = cx + math.cos(angle) * 133, cy + math.sin(angle) * 133
        count = sum(int(d.get("contributionCount", 0)) for d in days[i * 7:(i + 1) * 7])
        level = min(5, int(count / max_count * 5)) if count else 0
        x2, y2 = cx + math.cos(angle) * (143 + (count / max_count) * 8), cy + math.sin(angle) * (143 + (count / max_count) * 8)
        b += line(x1, y1, x2, y2, HEAT[level], 3, 'stroke-linecap="round"')
    b += f'<circle cx="{cx}" cy="{cy}" r="104" fill="{COL["panel2"]}" stroke="{COL["border"]}"/>'
    if avatar:
        b += f'<image class="avatar-photo" x="{cx-104}" y="{cy-104}" width="208" height="208" href="{avatar}" clip-path="url(#avatarClip)" opacity=".12"><animate attributeName="opacity" values=".08;1;1;.08" keyTimes="0;.28;.72;1" dur="14s" repeatCount="indefinite"/></image>'
        for index, color in enumerate(colors[:462]):
            col, row = index % 22, index // 22
            x, y = cx - 104 + col * 9.46, cy - 104 + row * 9.9
            dx = ((index * 37) % 181) - 90
            dy = ((index * 59) % 161) - 80
            rot = ((index * 13) % 110) - 55
            delay = (index % 80) * .009
            b += (f'<rect class="avatar-tile" x="{x:.2f}" y="{y:.2f}" width="9.8" height="10.2" fill="{color}" '
                  f'style="--dx:{dx}px;--dy:{dy}px;--r:{rot}deg;animation:assemble 14s ease-in-out {delay:.3f}s infinite"/>')
        b += f'<rect class="avatar-scan" x="{cx-105}" y="{cy-104}" width="210" height="208" fill="url(#shine)" clip-path="url(#avatarClip)"/>'
    else:
        b += f'<circle cx="{cx}" cy="{cy}" r="104" fill="#26292E"/>'
        b += text(cx, cy + 14, "".join(word[0] for word in P["name"].split()), 50, COL["butter"], 800, BODY, 'text-anchor="middle"')
    b += f'<circle cx="{cx+74}" cy="{cy+76}" r="10" fill="{COL["sage"]}" stroke="{COL["bg"]}" stroke-width="4"/>'
    orbit_keys = ["react", "nextdotjs", "javascript", "typescript", "redux", "threedotjs", "nodedotjs", "figma"]
    b += f'<circle cx="{cx}" cy="{cy}" r="164" fill="none" stroke="{COL["border"]}" stroke-width="1" stroke-dasharray="4 6"/>'
    for i, key in enumerate(orbit_keys):
        start = i * 45
        begin = i * -1.75
        for mode in ("smil-motion", "still-motion"):
            b += f'<g class="{mode}" transform="translate({cx} {cy})">'
            if mode == "smil-motion":
                b += (f'<g><animateMotion path="M0 -164a164 164 0 1 1 0 328a164 164 0 1 1 0 -328" '
                      f'begin="{begin}s" dur="14s" repeatCount="indefinite"/>')
                ix, iy = 0.0, 0.0
            else:
                angle = math.radians(start)
                ix, iy = math.cos(angle) * 164, math.sin(angle) * 164
                b += "<g>"
            b += f'<circle cx="{ix:.1f}" cy="{iy:.1f}" r="13" fill="{COL["panel"]}" stroke="{COL["border"]}"/>'
            b += icon(key, ix - 7, iy - 7, 14, dark_bg=True)
            b += "</g></g>"
    b += text(73, 474, avatar_label, 9, COL["muted"], 600, MONO, 'letter-spacing="1"')
    b += f'<path d="M67 495a8 8 0 0 1 16 0v7H67z" fill="{COL["panel2"]}" stroke="{COL["sage"]}"/>'
    b += text(91, 500, "FRONTEND · PRODUCT · CREATIVE WEB", 9, COL["sage"], 600, MONO)
    b += text(510, 119, "~/github $ whoami", 14, COL["sage"], 500, MONO)
    b += text(508, 198, P["name"], 70, COL["text"], 800, BODY)
    for index, role in enumerate(role_lines()):
        rw = width_for(role, 16, MONO)
        b += f'<g class="role-line role-{index}" style="opacity:0;animation:role-{index} 16s steps(1,end) infinite">'
        b += text(514, 238, role, 16, COL["orange"], 500, MONO)
        b += f'<rect x="{514 + rw + 6:.1f}" y="220" width="10" height="20" rx="1" fill="{COL["orange"]}" class="typing"/>'
        b += "</g>"
    b += line(514, 260, 1214, 260, COL["border"], 1)
    b += f'<circle cx="522" cy="285" r="7" fill="none" stroke="{COL["butter"]}" stroke-width="1.5"/><path d="M522 273v5m0 14v5m-12-12h5m14 0h5" stroke="{COL["butter"]}" stroke-width="1.5"/>'
    b += text(542, 290, P["location"], 14, COL["text"], 500)
    school = "MCA · K.L.N College of Engineering · 2023–2025"
    b += f'<path d="M515 311h15v14h-15zM519 315h7m-7 4h7m-7 4h5" fill="none" stroke="{COL["sage"]}" stroke-width="1.4"/>' + text(542, 327, school, 13, COL["muted"], 500)
    learning = "Learning · " + " / ".join(CFG["learning"][:2])
    b += f'<path d="M515 352h14m-7-7 7 7-7 7" fill="none" stroke="{COL["blush"]}" stroke-width="1.6"/>' + text(542, 361, learning, 13, COL["muted"], 500)
    metrics_list = [("FOLLOWERS", g["followers"]), ("STARS", g["stars"]),
                    ("REPOSITORIES", g["repositories"]), ("YEARLY CONTRIBUTIONS", g["contributions"])]
    for i, (label, value) in enumerate(metrics_list):
        x = 514 + i * 176
        b += rect(x, 390, 160, 62, COL["panel"], 12)
        b += text(x + 13, 413, label, 8, COL["muted"], 600, MONO)
        b += text(x + 13, 439, value if value is not None else "—", 19, COL["text"], 700, BODY)
    source = "SAMPLE METRICS" if SAMPLE else "LIVE GITHUB DATA"
    b += text(1214, 476, source, 9, COL["muted"], 500, MONO, 'text-anchor="end"')
    b += text(514, 476, f'github.com/{USER}', 9, COL["muted"], 500, MONO)
    style = (".avatar-tile{opacity:0;animation-name:assemble!important}@keyframes assemble{0%{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.35)}20%{opacity:1}38%,70%{opacity:1;transform:none}88%,100%{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.35)}}"
             "@keyframes role-0{0%,24%{opacity:1}25%,100%{opacity:0}}"
             "@keyframes role-1{0%,24%{opacity:0}25%,49%{opacity:1}50%,100%{opacity:0}}"
             "@keyframes role-2{0%,49%{opacity:0}50%,74%{opacity:1}75%,100%{opacity:0}}"
             "@keyframes role-3{0%,74%{opacity:0}75%,100%{opacity:1}}"
             ".avatar-scan{animation:scan 14s ease-in-out infinite;mix-blend-mode:screen;opacity:.34}"
             "@keyframes scan{0%,45%{transform:translateX(-150%);opacity:0}55%{opacity:.5}75%,100%{transform:translateX(150%);opacity:0}}")
    return base(1280, 520, "Bhogyaan — GitHub profile", "Frontend software engineer profile and live GitHub highlights.", b).replace("</style>", style + "</style>", 1)


def about(avatar: str | None) -> str:
    b = section_heading("02 / About me", "The short version, in chat-bubble form.")
    b += '<defs><clipPath id="miniAvatar"><circle cx="69" cy="104" r="20"/></clipPath></defs>'
    b += f'<circle cx="69" cy="104" r="20" fill="{COL["panel2"]}" stroke="{COL["border"]}"/>'
    if avatar:
        b += f'<image x="49" y="84" width="40" height="40" href="{avatar}" clip-path="url(#miniAvatar)"/>'
    else:
        b += text(69, 109, "B", 15, COL["butter"], 800, BODY, 'text-anchor="middle"')
    b += f'<circle cx="85" cy="119" r="5" fill="{COL["sage"]}"/>'
    b += text(100, 101, P["name"], 12, COL["text"], 700)
    b += text(100, 119, "online · usually replies in a commit", 10, COL["sage"], 500, MONO)
    b += line(34, 136, 1246, 136)
    messages = [
        ("q", "What do you build?"),
        ("a", "Thoughtful frontend products with a little motion and a lot of care."),
        ("q", "What are you working with?"),
        ("a", "React, Next.js, JavaScript, and APIs that make the experience useful."),
        ("q", "Anything beyond the interface?"),
        ("a", "3D scenes, browser media workflows, performance and delivery."),
        ("q", "What are you learning now?"),
        ("a", "Scalable application architecture and interactive web experiences."),
    ]
    for i, (kind, message) in enumerate(messages):
        y = 158 + i * 40
        w = min(780, max(160, width_for(message, 12, BODY) + 32))
        x = 54 if kind == "q" else 1226 - w
        color = COL["panel2"] if kind == "q" else COL["orange"]
        ink = COL["text"] if kind == "q" else COL["bg"]
        bubble = rect(x, y, w, 31, color, 12, "none")
        b += f'<g class="chat-line" style="opacity:0;animation:chat 22s ease-in-out infinite;animation-delay:{i*2.2:.2f}s">{bubble}'
        b += text(x + 16, y + 20.5, message, 12, ink, 700 if kind == "a" else 500)
        b += "</g>"
        tx = x if kind == "q" else 1226 - 46
        b += f'<g class="typing-dots" style="opacity:0;animation:typing-dot 22s ease-in-out infinite;animation-delay:{max(0, i*2.2-0.75):.2f}s">'
        b += rect(tx, y + 3, 46, 24, COL["panel2"], 10, COL["border"])
        for dot in range(3):
            b += f'<circle cx="{tx+13+dot*10}" cy="{y+15}" r="2.2" fill="{COL["muted"]}" class="pulse" style="animation-delay:{dot*.16}s"/>'
        b += "</g>"
    css = ("@keyframes chat{0%,1.5%{opacity:0;transform:translateY(5px)}3.5%,88%{opacity:1;transform:none}93%,100%{opacity:0}}"
           "@keyframes typing-dot{0%{opacity:0}1.5%,4%{opacity:1}5%,100%{opacity:0}}"
           ".static-mode .chat-line{opacity:1!important}.static-mode .typing-dots{display:none!important}"
           "@media(prefers-reduced-motion:reduce){.chat-line{opacity:1!important}.typing-dots{display:none!important}}")
    return base(1280, 500, "About — N R Bhogyaan", "A short introduction in a conversational format.", b).replace("</style>", css + "</style>", 1)


TECH = [
    ("react", "React.js"), ("nextdotjs", "Next.js"), ("javascript", "JavaScript ES6+"),
    ("redux", "Redux Toolkit"), ("html5", "HTML5"), ("css3", "CSS3"),
    ("tailwindcss", "Tailwind CSS"), ("gsap", "GSAP"), ("javascript", "Lenis"),
    ("framer", "Framer Motion"), ("threedotjs", "Three.js"), ("react", "React Three Fiber"),
    ("ffmpeg", "FFmpeg.wasm"), ("googlechrome", "WebCodecs API"), ("webassembly", "Mediabunny"),
    ("nodedotjs", "Node.js"), ("express", "Express.js"), ("php", "PHP"),
    ("postman", "REST APIs"), ("axios", "Axios"), ("mongodb", "MongoDB"),
    ("mysql", "MySQL"), ("git", "Git"), ("githubactions", "GitHub Actions"),
    ("amazonaws", "AWS"), ("vercel", "Vercel"), ("netlify", "Netlify"),
    ("render", "Render"), ("hostinger", "Hostinger hPanel"), ("postman", "Postman"),
    ("googlechrome", "Technical SEO"), ("googlechrome", "Core Web Vitals"),
    ("googlechrome", "Chrome Extensions"), ("react", "React Native"),
    ("expo", "Expo"), ("figma", "Figma"),
]


def tech_ball(cx: float, cy: float, key: str, label: str, scale: float = 1) -> str:
    radius = 20 * scale
    logo_size = 18 * scale
    brand = darken(ICON_DATA.get(key, {}).get("hex", "6B6257"))
    b = f'<circle cx="{cx}" cy="{cy+3*scale}" r="{radius+1}" fill="#000" opacity=".36" filter="url(#shadow)"/>'
    b += f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="url(#creamBall)" stroke="#FFFDF8" stroke-opacity=".55" stroke-width="1"/>'
    b += f'<ellipse cx="{cx-radius*.28}" cy="{cy-radius*.46}" rx="{radius*.32}" ry="{radius*.12}" fill="#FFF" opacity=".78"/>'
    b += icon(key, cx - logo_size / 2, cy - logo_size / 2, logo_size, "#" + brand.lstrip("#"))
    b += f'<title>{esc(label)}</title>'
    return b


def tech_stack() -> str:
    b = section_heading("03 / Tech stack", "Thirty-six tools, arranged as a little orbiting system.")
    b += '<defs><filter id="shadow" x="-.5" y="-.5" width="2" height="2"><feGaussianBlur stdDeviation="3"/></filter>'
    for i, color in enumerate((COL["orange"], COL["sage"], COL["butter"])):
        b += f'<clipPath id="back{i}"><rect x="0" y="{114+i*126}" width="1280" height="54"/></clipPath><clipPath id="front{i}"><rect x="0" y="{168+i*126}" width="1280" height="56"/></clipPath>'
    b += "</defs>"
    groups = [
        ("01 / INTERFACE", COL["sage"], TECH[:12]),
        ("02 / PRODUCT & API", COL["orange"], TECH[12:24]),
        ("03 / CREATIVE & DELIVERY", COL["butter"], TECH[24:]),
    ]
    for ring, (label, color, items) in enumerate(groups):
        cy = 170 + ring * 126
        b += f'<ellipse cx="640" cy="{cy}" rx="540" ry="48" fill="none" stroke="{color}" stroke-opacity=".5" stroke-dasharray="4 7" transform="rotate(-4 640 {cy})"/>'
        b += text(38, cy - 39, label, 10, color, 700, MONO, 'letter-spacing="1"')
        for layer in ("back", "front"):
            b += f'<g class="smil-motion" clip-path="url(#{layer}{ring})">'
            for i, (key, name) in enumerate(items):
                phase = i * (360 / len(items))
                rx, ry = 514, 42
                duration = 22 + ring * 4
                sweep = 1 if ring % 2 == 0 else 0
                path = f"M{rx} 0a{rx} {ry} 0 1 {sweep} {-2*rx} 0a{rx} {ry} 0 1 {sweep} {2*rx} 0"
                begin = -phase / 360 * duration
                b += f'<g transform="translate(640 {cy})"><g>'
                b += f'<animateMotion path="{path}" dur="{duration}s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
                b += "<g>"
                scale = ".78;1;.78" if layer == "back" else ".82;1.08;.82"
                opacity = ".48;.8;.48" if layer == "back" else ".7;1;.7"
                b += (f'<animateTransform attributeName="transform" type="scale" values="{scale}" dur="{duration}s" '
                      f'begin="{begin:.2f}s" repeatCount="indefinite"/><animate attributeName="opacity" values="{opacity}" '
                      f'dur="{duration}s" begin="{begin:.2f}s" repeatCount="indefinite"/>')
                b += tech_ball(0, 0, key, name, 1 if layer == "front" else .85)
                b += "</g></g></g>"
            b += "</g>"
        b += '<g class="still-motion">'
        for i, (key, name) in enumerate(items):
            angle = math.radians(i * 360 / len(items))
            x, y = 640 + 514 * math.cos(angle), cy + 42 * math.sin(angle)
            b += tech_ball(x, y, key, name, .95)
        b += "</g>"
    return base(1280, 530, "Tech stack — tools in orbit", "Thirty-six technology logos in animated orbital rings.", b)


def rank_for(g: dict[str, object]) -> str:
    score = int(g.get("commits") or 0) + int(g.get("pull_requests") or 0) * 3 + int(g.get("stars") or 0) * 2
    if score >= 5000: return "S"
    if score >= 1800: return "A+"
    if score >= 700: return "A"
    if score >= 250: return "A-"
    if score >= 70: return "B+"
    return "B"


def stats_half(g: dict[str, object]) -> str:
    width = 630
    b = section_heading("04 / GitHub stats", "Small signals from public work.", width)
    values = [    ("REPOSITORIES", g["repositories"]), ("STARS", g["stars"]),
              ("FOLLOWERS", g["followers"]), ("CONTRIBUTIONS", g["contributions"])]
    max_val = max([int(v or 0) for _, v in values] + [1])
    b += '<defs><linearGradient id="barFace" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#FFB95C"/><stop offset="1" stop-color="#FF8A3D"/></linearGradient></defs>'
    for i, (label, value) in enumerate(values):
        x, y = 36 + i * 94, 122
        raw = int(value or 0)
        height = 28 + (math.log1p(raw) / math.log1p(max_val)) * 112
        bar_x, floor = x + 21, 318
        b += f'<g class="stat-bar" style="animation-delay:{i*.16:.2f}s"><path d="M{bar_x} {floor-height}l14 -9v{height}l-14 9z" fill="{COL["orange"]}" opacity=".72"/>'
        b += f'<path d="M{bar_x+14} {floor-height-9}l14 9-14 9-14-9z" fill="{COL["butter"]}"/>'
        b += f'<rect x="{bar_x}" y="{floor-height}" width="14" height="{height}" fill="url(#barFace)"/></g>'
        b += text(bar_x + 7, floor - height - 19, value if value is not None else "—", 11, COL["text"], 700, MONO, f'text-anchor="middle" class="stat-value" style="animation-delay:{1+i*.16:.2f}s"')
        b += text(x + 2, 344, label, 7.5, COL["muted"], 600, MONO)
    b += line(28, 320, 596, 320, COL["border"], 1.5)
    b += f'<ellipse cx="514" cy="166" rx="54" ry="54" fill="url(#goldMetal)" stroke="{COL["butter"]}" stroke-width="2"/>'
    b += f'<ellipse cx="514" cy="166" rx="44" ry="44" fill="none" stroke="#FFF0A9" stroke-opacity=".8" stroke-dasharray="2 4"/>'
    ranks = ["S", "A+", "A", "A-", "B+", "B"]
    start = ranks.index(rank_for(g))
    for i, rank in enumerate(ranks[start:] + ranks[:start]):
        b += (f'<text x="514" y="175" fill="#FFF4CC" font-size="27" font-weight="800" font-family="{BODY}" '
              f'text-anchor="middle" class="rank rank-{i}" style="opacity:0">{rank}</text>')
    b += text(514, 238, "ACTIVITY TIERS", 9, COL["butter"], 700, MONO, 'text-anchor="middle"')
    b += text(514, 256, "illustrative score model", 8, COL["muted"], 500, MONO, 'text-anchor="middle"')
    b += text(34, 371, "DATA " + ("SAMPLE" if SAMPLE else "LIVE"), 9, COL["muted"], 500, MONO)
    b += text(284, 371, f'CONTRIBUTED-TO REPOS · {g.get("contributed_to") if g.get("contributed_to") is not None else "—"}', 8, COL["sage"], 500, MONO)
    css = (".stat-bar{transform-box:fill-box;transform-origin:bottom;animation:bar-rise 1.1s cubic-bezier(.2,.8,.2,1) both}"
           ".stat-value{opacity:0;animation:value-pop .45s ease-out .9s both}"
           "@keyframes bar-rise{from{transform:scaleY(.08);opacity:.3}to{transform:none;opacity:1}}"
           "@keyframes value-pop{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
           ".rank{opacity:0;animation:coin 36s linear infinite}"
           ".rank-0{animation-name:coin-first}")
    css += "".join(f".rank-{i}{{animation-delay:{i*6}s}}" for i in range(6))
    css += ("@keyframes coin-first{0%,15.5%{opacity:1;transform:scaleX(1)}16.66%,98.8%{opacity:0;transform:scaleX(.05)}100%{opacity:1;transform:scaleX(1)}}"
            "@keyframes coin{0%{opacity:0;transform:scaleX(.05)}1.2%,15.5%{opacity:1;transform:scaleX(1)}16.66%,100%{opacity:0;transform:scaleX(.05)}}"
            "@media(prefers-reduced-motion:reduce){.rank{opacity:0!important}.rank-0{opacity:1!important}}")
    return base(width, 395, "GitHub stats", "Contribution counts and an animated profile rank coin.", b).replace("</style>", css + "</style>", 1)


def sector(cx: float, cy: float, radius: float, start: float, end: float) -> str:
    x1, y1 = cx + radius * math.cos(start), cy + radius * math.sin(start)
    x2, y2 = cx + radius * math.cos(end), cy + radius * math.sin(end)
    large = 1 if end - start > math.pi else 0
    return f"M{cx:.2f} {cy:.2f}L{x1:.2f} {y1:.2f}A{radius} {radius} 0 {large} 1 {x2:.2f} {y2:.2f}Z"


def darken(hexcolor: str) -> str:
    rgb = [int(hexcolor[i:i+2], 16) for i in (0, 2, 4)]
    if max(rgb) > 190 and (max(rgb) - min(rgb) > 55 or min(rgb) > 205):
        rgb = [int(v * .68) for v in rgb]
    return "#" + "".join(f"{v:02X}" for v in rgb)


def languages_half(g: dict[str, object]) -> str:
    b = section_heading("05 / Languages", "Repository language bytes, not guesswork.", 630)
    all_languages = list(g["languages"])
    languages = all_languages[:5]
    total = sum(int(item["bytes"]) for item in all_languages)
    has_language_data = total > 0
    if has_language_data:
        others = max(0, sum(int(item["bytes"]) for item in all_languages) - sum(int(item["bytes"]) for item in languages))
        if others:
            languages.append({"name": "Other", "bytes": others, "color": "A29C94"})
    else:
        languages = []
    cx, cy, r = 171, 230, 99
    angle = -math.pi / 2
    palette = [COL["orange"], COL["butter"], COL["sage"], COL["blush"], "#C7B79C", "#6F746B"]
    b += f'<g transform="translate({cx} {cy}) scale(1 .74) translate({-cx} {-cy})">'
    b += f'<ellipse cx="{cx}" cy="{cy+20}" rx="{r+3}" ry="{r+3}" fill="#000" opacity=".4"/>'
    if not has_language_data:
        b += f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{COL["border"]}" stroke-width="16" stroke-dasharray="3 5"/>'
    for i, lang in enumerate(languages):
        share = int(lang["bytes"]) / total
        end = angle + share * 2 * math.pi
        fill = darken(str(lang.get("color") or palette[i % len(palette)]).lstrip("#"))
        b += f'<g class="donut-drop" style="animation-delay:{i*.22:.2f}s">'
        for depth in (16, 12, 8, 4):
            b += f'<path d="{sector(cx,cy+depth,r,angle,end)}" fill="{fill}" opacity=".55"/>'
        if i == 0:
            b += f'<g class="lang-top"><path d="{sector(cx,cy,r,angle,end)}" fill="{fill}" stroke="{COL["bg"]}" stroke-width="2"/></g>'
        else:
            b += f'<path d="{sector(cx,cy,r,angle,end)}" fill="{fill}" stroke="{COL["bg"]}" stroke-width="2"/>'
        b += "</g>"
        angle = end
    b += f'<circle cx="{cx}" cy="{cy}" r="53" fill="{COL["bg"]}" stroke="{COL["border"]}"/>'
    b += "</g>"
    b += text(cx, cy - 3, "NO DATA" if not has_language_data else "BYTES", 9, COL["muted"], 600, MONO, 'text-anchor="middle"')
    b += text(cx, cy + 20, "LANG" if has_language_data else "YET", 13, COL["text"], 700, BODY, 'text-anchor="middle"')
    legend = languages[:6] if has_language_data else [{"name": "Awaiting live language data", "bytes": 0, "color": "A29C94"}]
    for i, lang in enumerate(legend):
        y = 142 + i * 39
        color = darken(str(lang.get("color") or palette[i % len(palette)]).lstrip("#"))
        pct = int(int(lang["bytes"]) / total * 100) if has_language_data else 0
        b += f'<circle cx="316" cy="{y-4}" r="5" fill="{color}"/>'
        b += text(331, y, lang["name"], 11, COL["text"], 600)
        b += text(584, y, f"{pct}%" if has_language_data else "—", 11, COL["muted"], 600, MONO, 'text-anchor="end"')
        b += rect(331, y + 8, 250, 4, COL["border"], 2, "none")
        b += f'<rect x="331" y="{y+8}" width="{250*pct/100:.2f}" height="4" rx="2" fill="{color}"/>'
    b += text(35, 371, "SOURCE · " + ("SAMPLE" if SAMPLE else "GITHUB LANGUAGE BYTES"), 8, COL["muted"], 500, MONO)
    css = (".donut-drop{transform-box:fill-box;transform-origin:center;animation:donut-in 10s cubic-bezier(.2,.8,.2,1) infinite}"
           ".lang-top{animation:donut-lift 6s ease-in-out infinite}"
           "@keyframes donut-in{0%,100%{opacity:1;transform:translateY(0)}8%{opacity:0;transform:translateY(-28px)}18%,88%{opacity:1;transform:translateY(0)}}"
           "@keyframes donut-lift{0%,100%{transform:translateY(0)}50%{transform:translateY(-9px)}}")
    return base(630, 395, "Most used languages", "Language proportions based on public repository language bytes.", b).replace("</style>", css + "</style>", 1)


def streak_values(g: dict[str, object]) -> tuple[int, int, str, str]:
    days = list(g["days"])
    today = date.today()
    counts = {date.fromisoformat(d["date"]): int(d.get("contributionCount", 0)) for d in days if d.get("date")}
    dates = sorted(counts)
    current = 0
    cursor = today if counts.get(today, 0) else today - timedelta(days=1)
    current_end = cursor
    while counts.get(cursor, 0) > 0:
        current += 1
        cursor -= timedelta(days=1)
    current_start = current_end - timedelta(days=max(0, current - 1))
    best = run = 0
    best_end = None
    prev = None
    for d in dates:
        if counts[d] > 0 and prev == d - timedelta(days=1):
            run += 1
        elif counts[d] > 0:
            run = 1
        else:
            run = 0
        if run > best:
            best, best_end = run, d
        prev = d
    best_start = best_end - timedelta(days=max(0, best - 1)) if best_end else today
    current_range = f"{current_start:%b %d} – {current_end:%b %d}" if current else "No active streak"
    return current, best, current_range, f"{best_start:%b %d} – {best_end:%b %d}" if best_end else "No streak yet"


def streak(g: dict[str, object]) -> str:
    b = section_heading("06 / Contribution streak", "Consistency is built one small session at a time.")
    current, longest, current_range, longest_range = streak_values(g)
    b += f'<circle cx="244" cy="270" r="88" fill="none" stroke="{COL["border"]}" stroke-width="10"/>'
    b += f'<circle cx="244" cy="270" r="88" fill="none" stroke="{COL["orange"]}" stroke-width="10" stroke-linecap="round" stroke-dasharray="{min(current,90)/90*552:.1f} 552" transform="rotate(-90 244 270)"/>'
    b += f'<path d="M240 213c-5 18-21 25-18 46 2 17 16 27 31 23 19-5 24-28 11-43-4 14-13 17-17 8-4-10 1-20-7-34z" fill="{COL["orange"]}" class="float"/>'
    b += f'<path d="M247 248c-6 10-10 17-8 25 2 8 10 11 16 7 9-6 5-18-8-32z" fill="{COL["butter"]}" class="pulse"/>'
    b += text(244, 323, f"{current} day streak", 12, COL["text"], 700, BODY, 'text-anchor="middle"')
    cards = [
        ("TOTAL CONTRIBUTIONS", g["contributions"], "calendar year", COL["butter"]),
        ("CURRENT STREAK", current, current_range, COL["orange"]),
        ("LONGEST STREAK", longest, longest_range, COL["sage"]),
    ]
    for i, (label, value, range_text, color) in enumerate(cards):
        x = 520 + i * 224
        b += rect(x, 174, 195, 164, COL["panel"], 16)
        b += f'<circle cx="{x+26}" cy="204" r="5" fill="{color}"/>'
        b += text(x + 41, 208, label, 9, COL["muted"], 600, MONO)
        b += text(x + 22, 267, value if value is not None else "—", 35, COL["text"], 800, BODY)
        b += text(x + 22, 305, range_text, 10, color, 600, MONO)
    b += text(34, 383, "STREAK DATE RANGES ARE CALCULATED FROM THE CONTRIBUTION CALENDAR", 9, COL["muted"], 500, MONO)
    if SAMPLE:
        b += text(1244, 383, "SAMPLE DATA", 9, COL["orange"], 700, MONO, 'text-anchor="end"')
    return base(1280, 420, "Contribution streak", "Yearly contribution total, current streak and longest streak.", b)


def tetris(g: dict[str, object]) -> str:
    b = section_heading("07 / Contribution Tetris", "A year of small commits, falling into place.")
    days = list(g["days"])[-371:]
    while len(days) < 371:
        days.insert(0, {"date": "", "contributionCount": 0})
    max_count = max((int(d.get("contributionCount", 0)) for d in days), default=1) or 1
    cell, gap, x0, y0 = 14, 3, 113, 127
    for month in range(12):
        day = date(date.today().year, month + 1, 1)
        first_of_month = next((i for i, item in enumerate(days) if item.get("date") and
                               date.fromisoformat(item["date"]).year == day.year and
                               date.fromisoformat(item["date"]).month == day.month), None)
        if first_of_month is not None:
            column = first_of_month // 7
            b += text(x0 + column * (cell + gap), 259, day.strftime("%b").upper(), 8, COL["muted"], 500, MONO)
    for row in range(7):
        label = ["S", "M", "T", "W", "T", "F", "S"][row]
        b += text(85, y0 + row * (cell + gap) + 10, label, 7, COL["muted"], 500, MONO, 'text-anchor="middle"')
    today = date.today().isoformat()
    peak = max(days, key=lambda day: int(day.get("contributionCount", 0)))
    for col in range(53):
        for row in range(7):
            index = col * 7 + row
            item = days[index]
            count = int(item.get("contributionCount", 0))
            level = 0 if count == 0 else min(5, 1 + int(count / max_count * 4))
            x, y = x0 + col * (cell + gap), y0 + row * (cell + gap)
            delay = col * .025 + row * .008
            cls = "today-cell" if item.get("date") == today else ""
            b += (f'<rect class="tetris-cell {cls}" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" '
                  f'fill="{HEAT[level]}" mask="url(#gridLight)" style="--delay:{delay:.3f}s"><title>{esc(item.get("date") or "No date")}: {count} contributions</title></rect>')
    # Crane rail, travelling trolley and a small suspended block.
    b += '<defs><mask id="gridLight" maskUnits="userSpaceOnUse" x="0" y="0" width="1280" height="380"><rect x="0" y="0" width="1280" height="380" fill="#CFCFCF"/><rect class="grid-sweep" x="0" y="120" width="110" height="175" fill="white"/></mask></defs>'
    b += line(110, 78, 1002, 78, COL["border"], 5)
    b += f'<g class="smil-motion"><g><rect x="110" y="66" width="35" height="20" rx="5" fill="{COL["butter"]}"/><path d="M121 86v16m14-16v16m-14 0q7 11 14 0" fill="none" stroke="{COL["butter"]}" stroke-width="3"/><rect x="122" y="103" width="12" height="12" rx="2" fill="{COL["orange"]}"/><animateTransform attributeName="transform" type="translate" values="0 0;857 0;857 0;0 0" keyTimes="0;.38;.65;1" dur="16s" repeatCount="indefinite"/></g></g>'
    b += '<g class="still-motion"><rect x="550" y="66" width="35" height="20" rx="5" fill="#FFD45C"/><path d="M561 86v16m14-16v16m-14 0q7 11 14 0" fill="none" stroke="#FFD45C" stroke-width="3"/><rect x="562" y="103" width="12" height="12" rx="2" fill="#FF8A3D"/></g>'
    b += rect(1031, 119, 213, 106, COL["panel"], 14)
    b += text(1050, 147, "BUSIEST DAY", 9, COL["orange"], 700, MONO)
    b += text(1050, 177, peak.get("date") or "Unavailable", 15, COL["text"], 700, BODY)
    b += text(1050, 201, f'{peak.get("contributionCount", 0)} contributions', 11, COL["muted"], 500, MONO)
    b += text(1031, 263, "LESS", 8, COL["muted"], 500, MONO)
    for i, color in enumerate(HEAT):
        b += f'<rect x="{1068+i*21}" y="251" width="15" height="13" rx="3" fill="{color}"/>'
    b += text(1207, 263, "MORE", 8, COL["muted"], 500, MONO)
    b += text(1031, 304, f'{g["contributions"] or "—"} contributions this year', 11, COL["sage"], 600, MONO)
    if SAMPLE:
        b += text(1245, 342, "ILLUSTRATIVE SAMPLE GRID", 8, COL["orange"], 600, MONO, 'text-anchor="end"')
    css = ("@keyframes tetris-drop{0%{transform:translateY(-24px);opacity:0}10%{transform:translateY(2px);opacity:1}13%{transform:translateY(-2px)}16%,68%{transform:translateY(0);opacity:1}76%,100%{transform:translateY(12px) scale(1.12);opacity:0}}"
           ".tetris-cell{animation:tetris-drop 16s cubic-bezier(.2,.8,.2,1) var(--delay) infinite;transform-box:fill-box;transform-origin:center}"
           ".today-cell{animation:tetris-drop 16s cubic-bezier(.2,.8,.2,1) var(--delay) infinite,pulse 1.3s ease-in-out infinite;stroke:#FFD45C;stroke-width:1}"
           "@keyframes gridSweep{from{transform:translateX(-100px)}to{transform:translateX(1200px)}}.grid-sweep{animation:gridSweep 16s linear infinite}")
    return base(1280, 380, "Contribution Tetris", "Animated GitHub contribution grid, with a crane above the board.", b).replace("</style>", css + "</style>", 1)


def activity(g: dict[str, object]) -> str:
    b = section_heading("08 / Contribution activity", "Sixty days, translated into a small rising ribbon.")
    days = list(g["days"])[-60:]
    while len(days) < 60:
        days.insert(0, {"date": "", "contributionCount": 0})
    max_count = max([int(d.get("contributionCount", 0)) for d in days] + [1])
    points = []
    x0, y0, dx = 94, 290, 18
    for i, item in enumerate(days):
        value = int(item.get("contributionCount", 0))
        points.append((x0 + i * dx, y0 - 20 - math.log1p(value) / math.log1p(max_count) * 112))
    roof = " ".join(("M" if i == 0 else "L") + f"{x:.1f} {y:.1f}" for i, (x, y) in enumerate(points))
    ridge = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    b += '<defs><linearGradient id="ribbonFront" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#FFD45C"/><stop offset=".55" stop-color="#FFB44D"/><stop offset="1" stop-color="#FF8A3D"/></linearGradient><linearGradient id="ribbonRoof" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#FFE99A"/><stop offset="1" stop-color="#FF8A3D"/></linearGradient><mask id="sweepMask"><rect width="100%" height="100%" fill="white"/><rect class="activity-sweep" x="-80" y="80" width="130" height="230" fill="url(#shine)"/></mask></defs>'
    b += '<g class="ribbon-rise">'
    b += f'<path d="{roof}L{x0+59*dx} {y0}L{x0} {y0}Z" fill="url(#ribbonFront)" opacity=".92"/>'
    for i, ((x1, y1), (x2, y2)) in enumerate(zip(points, points[1:])):
        height_mix = min(1, max(0, ((y0 - (y1 + y2) / 2) - 20) / 112))
        start = (255, 212, 92)
        end = (255, 138, 61)
        rgb = tuple(round(a + (z - a) * height_mix) for a, z in zip(start, end))
        color = "#" + "".join(f"{channel:02X}" for channel in rgb)
        b += (f'<polygon points="{x1:.1f},{y1:.1f} {x2:.1f},{y2:.1f} '
              f'{x2:.1f},{y2+13:.1f} {x1:.1f},{y1+13:.1f}" fill="{color}" opacity=".94"/>')
    b += f'<path d="{roof}" fill="none" stroke="url(#ribbonRoof)" stroke-width="8" stroke-linejoin="round" mask="url(#sweepMask)"/>'
    for i in range(0, 61, 5):
        x = x0 + i * dx
        b += line(x, 164, x + 36, y0 + 1, COL["border"], .8, 'opacity=".55"')
    for y in (190, 220, 250, 280):
        b += line(x0, y, x0 + 59 * dx, y - 32, COL["border"], .7, 'opacity=".48"')
    peak_index = max(range(len(days)), key=lambda idx: int(days[idx].get("contributionCount", 0)))
    px, py = points[peak_index]
    b += f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="{COL["butter"]}" stroke="{COL["bg"]}" stroke-width="2"/>'
    b += rect(min(1045, px + 18), max(94, py - 31), 170, 36, COL["panel2"], 10, COL["border"])
    b += text(min(1058, px + 31), max(117, py - 8), f'{days[peak_index].get("contributionCount",0)} contributions · peak', 9, COL["butter"], 600, MONO)
    path = "M" + "L".join(ridge.split(" ")[i].replace(",", " ") for i in range(len(ridge.split(" "))))
    # The ridge-following dot is separate so its SMIL path is compact and deterministic.
    b += f'<g class="smil-motion"><circle r="5" fill="{COL["text"]}" stroke="{COL["orange"]}" stroke-width="3"><animateMotion path="{path}" dur="8s" repeatCount="indefinite"/></circle></g>'
    b += f'<circle class="still-motion" cx="{points[-1][0]}" cy="{points[-1][1]}" r="5" fill="{COL["text"]}" stroke="{COL["orange"]}" stroke-width="3"/>'
    b += "</g>"
    b += text(95, 328, days[0].get("date") or "60 DAYS AGO", 9, COL["muted"], 500, MONO)
    b += text(1164, 328, days[-1].get("date") or "TODAY", 9, COL["muted"], 500, MONO, 'text-anchor="end"')
    css = ("@keyframes activitySweep{from{transform:translateX(-100px)}to{transform:translateX(1300px)}}.activity-sweep{animation:activitySweep 8s linear infinite}"
           ".ribbon-rise{transform-box:fill-box;transform-origin:bottom;animation:ribbonRise 10s cubic-bezier(.2,.8,.2,1) infinite}"
           "@keyframes ribbonRise{0%,75%{opacity:1;transform:translateY(0)}85%{opacity:.2;transform:translateY(90px)}95%,100%{opacity:1;transform:translateY(0)}}")
    return base(1280, 370, "Contribution activity ribbon", "A sixty-day 3D-style activity ribbon with a moving ridge marker.", b).replace("</style>", css + "</style>", 1)


def trophy(g: dict[str, object]) -> str:
    b = section_heading("09 / Trophy cabinet", "Seven signals, ranked with a little ceremony.")
    b += '<defs>'
    for name, stops in (
        ("goldTurn", ("#805019", "#FFE997", "#BA7B22", "#FFF0A9", "#704112")),
        ("silverTurn", ("#52565A", "#F0EEE8", "#9EA1A0", "#F8F5ED", "#606468")),
        ("bronzeTurn", ("#693A26", "#F1AD74", "#A65E37", "#F4BE89", "#713C26")),
    ):
        b += (f'<linearGradient id="{name}" x1="-.5" y1="0" x2="1.5" y2="0">'
              f'<stop offset="0" stop-color="{stops[0]}"/><stop offset=".25" stop-color="{stops[1]}"/>'
              f'<stop offset=".5" stop-color="{stops[2]}"/><stop offset=".75" stop-color="{stops[3]}"/>'
              f'<stop offset="1" stop-color="{stops[4]}"/>'
              f'<animate attributeName="x1" values="-.5;0;-.5" dur="5s" repeatCount="indefinite"/>'
              f'<animate attributeName="x2" values="1.5;2;1.5" dur="5s" repeatCount="indefinite"/>'
              f'</linearGradient>')
    b += '</defs>'
    years = max(0, (datetime.now(timezone.utc) - datetime.fromisoformat(str(g["created_at"]).replace("Z", "+00:00"))).days // 365)
    values = [
        ("COMMITS", int(g.get("commits") or 0), 3000),
        ("STARS", int(g.get("stars") or 0), 250),
        ("PULL REQUESTS", int(g.get("pull_requests") or 0), 200),
        ("REPOSITORIES", int(g.get("repositories") or 0), 50),
        ("FOLLOWERS", int(g.get("followers") or 0), 100),
        ("ISSUES", int(g.get("issues") or 0), 100),
        ("YEARS", years, 5),
    ]
    for i, (label, value, target) in enumerate(values):
        x = 42 + (i % 4) * 306
        y = 108 if i < 4 else 260
        metal = "goldTurn" if value >= target else "silverTurn" if value >= target * .4 else "bronzeTurn"
        metal_color = COL["butter"] if metal == "goldTurn" else "#D4D4CE" if metal == "silverTurn" else "#D99A70"
        b += f'<ellipse cx="{x+101}" cy="{y+107}" rx="78" ry="12" fill="#000" opacity=".42"/>'
        b += f'<g class="float" style="animation-delay:{i*.2:.2f}s">'
        b += f'<path d="M{x+77} {y+12}h48l-4 38q-20 20-40 0z" fill="url(#{metal})" stroke="{metal_color}"/>'
        b += f'<path d="M{x+78} {y+18}h-25q0 32 40 36m30-36h25q0 32-40 36" fill="none" stroke="url(#{metal})" stroke-width="9"/>'
        b += text(x + 101, y + 41, ["I", "II", "III", "IV", "V", "VI", "VII"][i], 12, "#FFF4CC", 800, MONO, 'text-anchor="middle"')
        b += '</g>'
        b += f'<path d="M{x+99} {y+56}v22m-21 6h42l8 13h-58z" fill="url(#{metal})" stroke="{COL["border"]}"/>'
        b += rect(x + 12, y + 110, 178, 8, COL["border"], 4, "none")
        b += f'<rect x="{x+12}" y="{y+110}" width="{178*min(1,value/target):.1f}" height="8" rx="4" fill="{metal_color}"/>'
        b += text(x + 12, y + 139, label, 9, COL["muted"], 700, MONO)
        b += text(x + 190, y + 139, value if not SAMPLE else f"{value}*", 12, metal_color, 700, MONO, 'text-anchor="end"')
        b += f'<g class="pulse"><ellipse cx="{x+101}" cy="{y-3}" rx="34" ry="8" fill="{metal_color}" opacity=".16"/></g>'
    b += text(42, 424, "METAL LEVELS · GOLD / SILVER / BRONZE · THRESHOLDS SCALE WITH EACH SIGNAL", 9, COL["muted"], 500, MONO)
    if SAMPLE:
        b += text(1238, 424, "* SAMPLE", 9, COL["orange"], 700, MONO, 'text-anchor="end"')
    return base(1280, 450, "Trophy cabinet", "Seven animated metal trophy illustrations with thresholds and progress bars.", b)


def achievement_glyph(name: str, cx: float, cy: float, color: str) -> str:
    key = name.lower()
    if "shark" in key:
        return (f'<path d="M{cx-20} {cy+12}q16-24 22-32 4 14 14 24-12 6-36 8z" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'
                f'<path d="M{cx-22} {cy+17}q11-5 22 0t22 0" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>')
    if "quickdraw" in key:
        return f'<path d="M{cx+4} {cy-22}l-16 22h12l-4 20 18-24h-12z" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'
    if "yolo" in key:
        return (f'<path d="M{cx} {cy-22}c9 9 11 21 6 33h-12c-5-12-3-24 6-33z" fill="none" stroke="{color}" stroke-width="2"/>'
                f'<circle cx="{cx}" cy="{cy-4}" r="4" fill="{color}"/>')
    if "pair" in key:
        return (f'<circle cx="{cx-9}" cy="{cy}" r="11" fill="none" stroke="{color}" stroke-width="2"/>'
                f'<circle cx="{cx+9}" cy="{cy}" r="11" fill="none" stroke="{color}" stroke-width="2"/>')
    if "galaxy" in key:
        return (f'<ellipse cx="{cx}" cy="{cy}" rx="20" ry="8" transform="rotate(-25 {cx} {cy})" fill="none" stroke="{color}" stroke-width="1.8"/>'
                f'<ellipse cx="{cx}" cy="{cy}" rx="20" ry="8" transform="rotate(25 {cx} {cy})" fill="none" stroke="{color}" stroke-width="1.8"/>'
                f'<circle cx="{cx}" cy="{cy}" r="4" fill="{color}"/>')
    return (f'<path d="M{cx} {cy-23}l7 16 17 2-12 12 3 17-15-8-15 8 3-17-12-12 17-2z" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'
            f'<circle cx="{cx}" cy="{cy+2}" r="4" fill="{color}"/>')


def achievement_card(g: dict[str, object]) -> str:
    names = list(g.get("achievements", []))[:10]
    if not names:
        names = ["No achievements found"]
    b = section_heading("10 / GitHub achievements", "The profile badges, redrawn as a tiny collection.")
    for i, name in enumerate(names):
        x = 50 + (i % 5) * 244
        y = 126 + (i // 5) * 160
        color = [COL["butter"], "#C7C9C6", "#D99A70", COL["sage"], COL["blush"]][i % 5]
        points = " ".join(f"{x+68+53*math.cos(math.radians(60*j-30)):.1f},{y+45+53*math.sin(math.radians(60*j-30)):.1f}" for j in range(6))
        b += f'<g class="badge-flip" style="animation-delay:{i*.35:.2f}s"><polygon points="{points}" fill="{COL["panel2"]}" stroke="{color}" stroke-width="2"/>'
        b += achievement_glyph(name, x + 68, y + 45, color)
        b += text(x + 68, y + 121, name, 10, COL["text"], 700, BODY, 'text-anchor="middle"')
        tier = g.get("tiers", {}).get(name)
        if tier:
            b += f'<rect x="{x+104}" y="{y+128}" width="36" height="18" rx="9" fill="{COL["orange"]}"/>'
            b += text(x + 122, y + 140.5, tier, 9, COL["bg"], 700, MONO, 'text-anchor="middle"')
        b += "</g>"
    source = g.get("achievement_source", "SAMPLE ACHIEVEMENTS")
    b += text(50, 445, str(source).upper(), 9, COL["muted"], 500, MONO)
    if str(source).startswith("SAMPLE"):
        b += text(1232, 445, "SAMPLE BADGES — CHECK YOUR PROFILE", 9, COL["orange"], 600, MONO, 'text-anchor="end"')
    css = ("@keyframes badgeFlip{0%,72%{transform:scaleX(1)}80%{transform:scaleX(.08)}88%,100%{transform:scaleX(1)}}"
           ".badge-flip{transform-box:fill-box;transform-origin:center;animation:badgeFlip 9s ease-in-out infinite}")
    return base(1280, 475, "GitHub achievements", "Achievement badges with original geometric glyphs and tier chips.", b).replace("</style>", css + "</style>", 1)


def coding_platforms() -> str:
    b = section_heading("11 / Competitive programming", "Progress counts are ready for your verified numbers.")
    platforms = [
        ("leetcode", "LeetCode", COL["orange"], "leetcode_count"),
        ("codechef", "CodeChef", COL["blush"], "codechef_count"),
        ("geeksforgeeks", "GeeksforGeeks", COL["sage"], "geeksforgeeks_count"),
        ("hackerrank", "HackerRank", COL["butter"], "hackerrank_count"),
    ]
    b += "<defs>"
    for i in range(4):
        x = 36 + i * 306
        b += f'<clipPath id="cpCard{i}"><rect x="{x}" y="108" width="280" height="210" rx="18"/></clipPath>'
    b += "</defs>"
    for i, (key, name, color, field) in enumerate(platforms):
        x = 36 + i * 306
        b += f'<g class="float" style="animation-delay:{i*.25:.2f}s">'
        b += rect(x, 108, 280, 210, color, 18, "none")
        b += f'<g clip-path="url(#cpCard{i})">'
        b += f'<g opacity=".14">{icon(key, x + 168, 134, 128, "#0F1012")}</g>'
        b += f'<rect x="{x}" y="108" width="120" height="210" fill="url(#shine)" opacity=".28" class="shine-sweep"/>'
        b += "</g>"
        b += text(x + 20, 148, name.upper(), 11, COL["bg"], 800, MONO)
        count = CFG.get("coding_platforms", {}).get(field)
        b += text(x + 20, 226, count if count is not None else "NOT SET", 26, COL["bg"], 800, BODY)
        b += text(x + 20, 250, "SOLVED / VERIFIED COUNT", 8, COL["bg"], 600, MONO)
        b += f'<rect x="{x+20}" y="277" width="226" height="5" rx="2.5" fill="#0F1012" opacity=".16"/>'
        if count is not None and str(count).isdigit():
            fill_w = min(226, max(12, int(count) / 500 * 226))
            b += f'<rect x="{x+20}" y="277" width="{fill_w:.1f}" height="5" rx="2.5" fill="#0F1012"/>'
        b += text(x + 20, 301, "ADD COUNT IN config.json" if count is None else "PROFILE COUNT", 8, COL["bg"], 600, MONO)
        b += "</g>"
    return base(1280, 360, "Competitive programming", "Four developer platforms with editable, verified problem counts.", b)


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def projects() -> str:
    b = section_heading("12 / Selected projects", "Four product builds, from spatial tools to browser media.")
    fills = [COL["orange"], COL["blush"], COL["sage"], COL["butter"]]
    for i, project in enumerate(CFG["projects"][:4]):
        x, y = 36 + i * 306, 108
        fill = fills[i]
        name = project["name"]
        description = project["features"][0] + " · " + project["features"][1]
        repo = project.get("repo_url") or f"https://github.com/{USER}?tab=repositories"
        title_lines = wrap_text(name, 244, 15, "B800", 2)
        desc_lines = wrap_text(description, 244, 10, "B500", 2)
        b += f'<a href="{esc(repo)}" target="_blank" rel="noopener">'
        b += rect(x, y, 280, 211, fill, 18, "none")
        b += f'<rect x="{x+18}" y="{y+16}" width="54" height="19" rx="9.5" fill="#0F1012" opacity=".13"/>'
        b += text(x + 45, y + 28.5, "Public", 8.5, COL["bg"], 700, MONO, 'text-anchor="middle"')
        for li, tline in enumerate(title_lines):
            b += text(x + 18, y + 58 + li * 20, tline, 15, COL["bg"], 800, BODY)
        for li, dline in enumerate(desc_lines):
            b += text(x + 18, y + 106 + li * 15, dline, 10, COL["bg"], 500, BODY)
        lang_w = max(72, width_for(project["stack"][0], 8.5, MONO) + 20)
        b += f'<rect x="{x+18}" y="{y+142}" width="{lang_w:.1f}" height="20" rx="10" fill="#0F1012" opacity=".13"/>'
        b += text(x + 28, y + 155.5, project["stack"][0], 8.5, COL["bg"], 700, MONO)
        for j, key in enumerate([{"React.js": "react", "Three.js": "threedotjs", "JavaScript": "javascript",
                                 "Tailwind CSS": "tailwindcss", "FFmpeg.wasm": "ffmpeg",
                                 "React Three Fiber": "react", "Vite": "vite", "REST APIs": "postman",
                                 "MongoDB": "mongodb", "Node.js": "nodedotjs", "MySQL": "mysql"}.get(item, "github")
                                for item in project["stack"][:4]]):
            b += f'<circle cx="{x+28+j*26}" cy="{y+184}" r="10" fill="#0F1012" opacity=".13"/>'
            b += icon(key, x + 21 + j * 26, y + 177, 14, COL["bg"])
        b += f'<path d="M{x+212} {y+184}h42" stroke="{COL["bg"]}" stroke-width="1.4"/><path d="M{x+247} {y+178}l7 6-7 6" fill="none" stroke="{COL["bg"]}" stroke-width="1.4"/>'
        b += "</a>"
    b += text(36, 349, "PROJECT LINKS POINT TO YOUR REPOSITORIES UNTIL INDIVIDUAL REPO URLS ARE PROVIDED", 9, COL["muted"], 500, MONO)
    return base(1280, 375, "Selected projects", "Four pinned-repository style cards based on the configured project list.", b)


def link_items() -> list[tuple[str, str, str, str]]:
    p = P
    return [
        ("13-btn-github.svg", "github", "GitHub", p.get("github_url", "")),
        ("13-btn-email.svg", "gmail", "Email", "mailto:" + p.get("email", "") if p.get("email") else ""),
        ("13-btn-linkedin.svg", "linkedin", "LinkedIn", p.get("linkedin_url", "")),
        ("13-btn-leetcode.svg", "leetcode", "LeetCode", p.get("leetcode_url", "")),
        ("13-btn-codechef.svg", "codechef", "CodeChef", p.get("codechef_url", "")),
        ("13-btn-geeksforgeeks.svg", "geeksforgeeks", "GeeksforGeeks", p.get("geeksforgeeks_url", "")),
        ("13-btn-hackerrank.svg", "hackerrank", "HackerRank", p.get("hackerrank_url", "")),
    ]


def link_button(key: str, label: str, url: str) -> str:
    w, h = 172, 62
    b = ""
    if url:
        b += f'<a href="{esc(url)}" target="_blank" rel="noopener">'
    b += f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14" fill="{COL["panel"]}" stroke="{COL["border"]}"/>'
    b += icon(key, 15, 20, 20, dark_bg=True)
    b += text(44, 34.5, label.upper(), 9.5, COL["text"], 700, MONO)
    b += f'<rect class="smil-motion" x="14" y="54" width="0" height="2.5" rx="1.25" fill="{COL["orange"]}"><animate attributeName="width" values="0;144;0" dur="5s" repeatCount="indefinite"/></rect>'
    b += f'<rect class="still-motion" x="14" y="54" width="144" height="2.5" rx="1.25" fill="{COL["orange"]}"/>'
    if url:
        b += "</a>"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">'
            f'<title id="title">{esc(label)}</title><desc id="desc">{esc(label)} profile link button.</desc>'
            f'{defs()}{b}</svg>')


def footer_card() -> str:
    b = text(640, 38, "Thanks for stopping by — let's build something that scales.", 13, COL["muted"], 500, MONO, 'text-anchor="middle" class="footer-type"')
    if any(not url for _, _, _, url in link_items()):
        b += text(640, 58, "Add your remaining profile links in config.json", 8.5, COL["muted"], 500, MONO, 'text-anchor="middle"')
    css = (".footer-type{clip-path:inset(0 100% 0 0);animation:typewriter 7s steps(58,end) infinite}"
           "@keyframes typewriter{0%,12%{clip-path:inset(0 100% 0 0)}65%,100%{clip-path:inset(0 0 0 0)}}"
           ".static-mode .footer-type{clip-path:none!important}"
           "@media(prefers-reduced-motion:reduce){.footer-type{clip-path:none!important}}")
    return base(1280, 76, "Footer", "Monospace typed sign-off.", b).replace("</style>", css + "</style>", 1)


CARD_FILES = [
    "01-header.svg", "02-about.svg", "03-tech-stack.svg",
    "04-github-stats.svg", "05-languages.svg", "06-streak.svg",
    "07-contribution-tetris.svg", "08-activity-ribbon.svg", "09-trophy-cabinet.svg",
    "10-achievements.svg", "11-coding-platforms.svg", "12-projects.svg",
    "13-btn-github.svg", "13-btn-email.svg", "13-btn-linkedin.svg",
    "13-btn-leetcode.svg", "13-btn-codechef.svg", "13-btn-geeksforgeeks.svg",
    "13-btn-hackerrank.svg", "14-footer.svg",
]


def readme() -> None:
    profile_link = esc(P.get("github_url", f"https://github.com/{USER}"))
    komarev = (f'<img src="https://komarev.com/ghpvc/?username={urllib.parse.quote(USER)}'
               f'&color=FF8A3D&style=flat-square&label=PROFILE+VIEWS" alt="Profile views"/>')
    btn_tags = []
    for fname, _, label, url in link_items():
        img = f'<img src="profile/cards/{fname}" alt="{esc(label)}" width="13.4%"/>'
        btn_tags.append(f'<a href="{esc(url)}">{img}</a>' if url else img)
    lines = [
        "<div align=\"center\">",
        "",
        f"# {P['name']}",
        f"### {P['headline']} · {P['designation']} @ {P['company']}",
        f"**{P['location']}** · {P['experience']}",
        "",
        "</div>",
        "",
        f'<p align="center"><img src="profile/cards/{CARD_FILES[0]}" alt="Animated profile header" width="100%"/></p>',
        f'<p align="center">{komarev}</p>',
        f'<p align="center"><img src="profile/cards/{CARD_FILES[1]}" alt="About me" width="100%"/></p>',
        f'<p align="center"><img src="profile/cards/{CARD_FILES[2]}" alt="Tech stack" width="100%"/></p>',
        "",
        '<p align="center">',
        f'<img src="profile/cards/{CARD_FILES[3]}" alt="GitHub stats" width="49%"/>',
        f'<img src="profile/cards/{CARD_FILES[4]}" alt="Most used languages" width="49%"/>',
        "</p>",
        f'<p align="center"><img src="profile/cards/{CARD_FILES[5]}" alt="Contribution streak" width="100%"/></p>',
        f'<p align="center"><img src="profile/cards/{CARD_FILES[6]}" alt="Contribution Tetris" width="100%"/></p>',
        f'<p align="center"><img src="profile/cards/{CARD_FILES[7]}" alt="Contribution activity" width="100%"/></p>',
        f'<p align="center"><img src="profile/cards/{CARD_FILES[8]}" alt="Trophy cabinet" width="100%"/></p>',
        f'<p align="center"><img src="profile/cards/{CARD_FILES[9]}" alt="GitHub achievements" width="100%"/></p>',
        f'<p align="center"><img src="profile/cards/{CARD_FILES[10]}" alt="Competitive programming" width="100%"/></p>',
        f'<p align="center"><img src="profile/cards/{CARD_FILES[11]}" alt="Selected projects" width="100%"/></p>',
        '<p align="center">',
        *btn_tags,
        "</p>",
        f'<p align="center"><img src="profile/cards/{CARD_FILES[19]}" alt="Footer" width="100%"/></p>',
        "",
        "### Profile notes",
        "",
        f"- [GitHub profile]({profile_link}) · GitHub metrics are fetched with GraphQL when `GITHUB_TOKEN` is available.",
        "- Missing platform counts and social/project URLs remain clearly marked until verified values are added to `config.json`.",
        "- Set `STATIC=1` to render a no-network preview; sample metrics and avatar are labelled.",
        "",
    ]
    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    CARDS.mkdir(parents=True, exist_ok=True)
    load_icon_data()
    get_fonts()
    data = metrics()
    scrape_achievements(data)
    avatar, colors, avatar_label = load_avatar()
    cards = [
        (CARD_FILES[0], lambda: hero(data, avatar, colors, avatar_label)),
        (CARD_FILES[1], lambda: about(avatar)),
        (CARD_FILES[2], tech_stack),
        (CARD_FILES[3], lambda: stats_half(data)),
        (CARD_FILES[4], lambda: languages_half(data)),
        (CARD_FILES[5], lambda: streak(data)),
        (CARD_FILES[6], lambda: tetris(data)),
        (CARD_FILES[7], lambda: activity(data)),
        (CARD_FILES[8], lambda: trophy(data)),
        (CARD_FILES[9], lambda: achievement_card(data)),
        (CARD_FILES[10], coding_platforms),
        (CARD_FILES[11], projects),
        *[(fname, (lambda k=key, lbl=label, u=url: link_button(k, lbl, u))) for fname, key, label, url in link_items()],
        (CARD_FILES[19], footer_card),
    ]
    for filename, render in cards:
        save_card(filename, render())
    keep = set(CARD_FILES)
    for existing in CARDS.glob("*.svg"):
        if existing.name not in keep:
            existing.unlink()
    readme()
    print(f"Generated {len(cards)} cards and README.md ({data['source']}).")


if __name__ == "__main__":
    main()
